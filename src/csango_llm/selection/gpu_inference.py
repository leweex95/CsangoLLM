"""Offline inference for pinned base models and checksum-verified adapters."""

import hashlib
import json
import os
from pathlib import Path

from csango_llm.training.research_qlora import messages, sha256


class BaseInference:
    def __init__(self, config: dict, device: int = 0):
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        import torch  # pyright: ignore[reportMissingImports]
        from transformers import (  # pyright: ignore[reportMissingImports]
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
        )

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA required")
        if device < 0 or device >= torch.cuda.device_count():
            raise ValueError("CUDA device unavailable")
        self.device, self.torch = device, torch
        self.tokenizer = AutoTokenizer.from_pretrained(
            config["model_id"],
            revision=config["revision"],
            local_files_only=True,
            trust_remote_code=False,
        )
        quant = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
        self.model = AutoModelForCausalLM.from_pretrained(
            config["model_id"],
            revision=config["revision"],
            local_files_only=True,
            quantization_config=quant,
            device_map={"": device},
            torch_dtype=torch.float16,
            trust_remote_code=False,
        ).eval()
        identity = ["unadapted", config["model_id"], config["revision"]]
        self.identity = hashlib.sha256(json.dumps(identity).encode()).hexdigest()

    def __call__(self, prompt: str, decoding: dict) -> str:
        if set(decoding) != {"max_new_tokens", "do_sample"} or decoding["do_sample"] is not False:
            raise ValueError("deterministic decoding settings required")
        if not 1 <= int(decoding["max_new_tokens"]) <= 512:
            raise ValueError("invalid generation length")
        inputs = self.tokenizer.apply_chat_template(
            messages(prompt),
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
            return_tensors="pt",
        ).to(f"cuda:{self.device}")
        with self.torch.inference_mode():
            output = self.model.generate(inputs, **decoding)
        return self.tokenizer.decode(
            output[0, inputs.shape[-1] :], skip_special_tokens=True
        ).strip()


class GpuInference(BaseInference):
    def __init__(self, run: Path, device: int = 0):
        report = json.loads((run / "training_report.json").read_bytes())
        inventory = report["export_sha256"]
        if (
            not inventory
            or not {"adapter_config.json", "adapter_model.safetensors"} <= inventory.keys()
        ):
            raise ValueError("adapter inventory required")
        for name, expected in inventory.items():
            path = (run / "adapter" / name).resolve()
            if not path.is_relative_to((run / "adapter").resolve()) or sha256(path) != expected:
                raise ValueError("adapter checksum differs")
        super().__init__(report["identity"]["config"], device)
        from peft import PeftModel  # pyright: ignore[reportMissingImports]

        self.model = PeftModel.from_pretrained(
            self.model, run / "adapter", local_files_only=True
        ).eval()
        self.identity = sha256(run / "training_report.json")
