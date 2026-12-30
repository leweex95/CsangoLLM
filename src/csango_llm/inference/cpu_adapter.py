"""Serve or evaluate a checksum-verified local CPU LoRA adapter."""

import argparse
import hashlib
import json
import os
import threading
from contextlib import nullcontext
from pathlib import Path


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_files(root: Path, inventory: dict[str, str]) -> None:
    if not inventory or any(Path(name).name != name or name in (".", "..") for name in inventory):
        raise ValueError("invalid artifact inventory")
    for name, expected in inventory.items():
        if digest(root / name) != expected:
            raise ValueError("artifact checksum mismatch")


class CpuAdapter:
    is_mock = False
    model_id = "qwen25-05b-cpu-v1"

    def __init__(self, base: Path, run: Path, threads: int = 4):
        if threads < 1:
            raise ValueError("positive thread count required")
        report = json.loads((run / "report.json").read_text(encoding="utf-8"))
        if report.get("kind") != "exploratory_cpu_lora":
            raise ValueError("unsupported training report")
        verify_files(base, report["base_files"])
        verify_files(run / "adapter", report["adapter_files"])
        if (
            not {"adapter_config.json", "adapter_model.safetensors"}
            <= report["adapter_files"].keys()
        ):
            raise ValueError("missing adapter files")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        import torch  # pyright: ignore[reportMissingImports]
        from peft import PeftModel  # pyright: ignore[reportMissingImports]
        from transformers import (  # pyright: ignore[reportMissingImports]
            AutoModelForCausalLM,
            AutoTokenizer,
        )

        torch.set_num_threads(threads)
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(
            base, local_files_only=True, dtype=torch.float32
        )
        self.net = PeftModel.from_pretrained(model, run / "adapter", local_files_only=True).eval()
        self.model_version = digest(run / "report.json")[:16]
        self.lock = threading.Lock()

    def available(self) -> bool:
        return True

    def generate(self, text: str, instruction: str, *, base: bool = False) -> str:
        messages = [{"role": "system", "content": instruction}, {"role": "user", "content": text}]
        with self.lock, self.torch.inference_mode():
            inputs = self.tokenizer.apply_chat_template(
                messages, tokenize=True, add_generation_prompt=True, return_tensors="pt"
            )
            if inputs.shape[-1] > 512:
                raise ValueError("input exceeds token limit")
            with self.net.disable_adapter() if base else nullcontext():
                output = self.net.generate(
                    inputs,
                    max_new_tokens=64,
                    do_sample=False,
                    pad_token_id=self.tokenizer.eos_token_id,
                )
            return self.tokenizer.decode(
                output[0, inputs.shape[-1] :], skip_special_tokens=True
            ).strip()

    def translate(self, text: str, model: str | None = None) -> str:
        if model is not None and model != self.model_id:
            raise ValueError("unknown model")
        return self.generate(
            text, "Translate standard Hungarian into Northern Csángó. Return only the translation."
        )


def main() -> None:
    from csango_llm.api.server import create_server
    from csango_llm.api.service import Service
    from csango_llm.inference.telemetry import ObservedService, RuntimeTelemetry

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--origin", action="append", default=[])
    parser.add_argument("--telemetry-receipt", type=Path, help="Local aggregate JSON receipt")
    parser.add_argument("--telemetry-interval", type=float, default=10,
                        help="Seconds between writes")
    args = parser.parse_args()
    telemetry = (RuntimeTelemetry(args.telemetry_receipt, args.telemetry_interval)
                 if args.telemetry_receipt else None)
    provider = CpuAdapter(args.base, args.run, args.threads)
    if telemetry:
        service = ObservedService(provider, production=True, timeout=120, concurrency=1,
                                  telemetry=telemetry)
    else:
        service = Service(provider, production=True, timeout=120, concurrency=1)
    try:
        server = create_server(("127.0.0.1", args.port), service, origins=tuple(args.origin))
        try:
            if telemetry:
                telemetry.start(service.ready)
            print(f"CPU LoRA API listening on http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        service.close()
        if telemetry:
            telemetry.stop()


if __name__ == "__main__":
    main()
