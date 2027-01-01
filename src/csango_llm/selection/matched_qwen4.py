"""Experimental, private validation-only Qwen4 base/adapter comparison."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import statistics
import time
from pathlib import Path

from csango_llm.evaluation.metrics import chrf_pp

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"
INSTRUCTION = "Translate standard Hungarian into Northern Csángó. Return only the translation."


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_base(root: Path, inventory: dict) -> None:
    if (inventory["model_id"], inventory["revision"]) != (MODEL, REVISION):
        raise ValueError("unexpected base identity")
    files = inventory["files"]
    required = {"config.json", "tokenizer_config.json", "tokenizer.json",
                "model.safetensors.index.json"}
    if not required <= files.keys() or not any(n.endswith(".safetensors") for n in files):
        raise ValueError("incomplete base inventory")
    for name, spec in files.items():
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("invalid base filename")
        path = root / name
        if path.stat().st_size != spec["size"]:
            raise ValueError("base file size differs")
        if "sha256" in spec:
            actual = sha256(path)
            expected = spec["sha256"]
        else:
            h = hashlib.sha1(f"blob {spec['size']}\0".encode())
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(block)
            actual, expected = h.hexdigest(), spec["git_blob_sha1"]
        if actual != expected:
            raise ValueError("base file checksum differs")


def load_private(data: Path, run: Path) -> tuple[list[dict], dict]:
    """Bind the private ordered validation file and adapter to the saved run."""
    saved = json.loads((run / "selection.json").read_bytes())
    if (saved["model"], saved["revision"]) != (MODEL, REVISION):
        raise ValueError("unexpected adapter identity")
    if sha256(data / "validation.jsonl") != saved["validation_sha256"]:
        raise ValueError("validation checksum differs")
    if sha256(run / "report.json") != saved["report_sha256"]:
        raise ValueError("training report checksum differs")
    report = json.loads((run / "report.json").read_bytes())
    if (report.get("model"), report.get("revision")) != (MODEL, REVISION):
        raise ValueError("training report identity differs")
    files = saved["adapter_files"]
    if not {"adapter_config.json", "adapter_model.safetensors"} <= files.keys():
        raise ValueError("adapter inventory required")
    root = (run / "adapter").resolve()
    for name, expected in files.items():
        if Path(name).name != name or not (root / name).resolve().is_relative_to(root):
            raise ValueError("invalid adapter filename")
        if sha256(root / name) != expected:
            raise ValueError("adapter checksum differs")
    config = json.loads((root / "adapter_config.json").read_bytes())
    if config.get("base_model_name_or_path") != MODEL or config.get("revision") not in (
        None, REVISION
    ):
        raise ValueError("adapter base differs")
    rows = [json.loads(line) for line in (data / "validation.jsonl").read_bytes().splitlines()]
    if not rows or any(not isinstance(r.get(k), str) or not r[k].strip()
                       for r in rows for k in ("hu", "cs_text")):
        raise ValueError("invalid validation pairs")
    return rows, saved


def summarize(rows: list[dict], records: list[dict]) -> dict:
    if not rows or len(rows) != len(records):
        raise ValueError("unpaired predictions")
    refs = [r["cs_text"] for r in rows]
    outputs = ["" if r["failed"] else r["output"] for r in records]
    return {
        "corpus_chrf_pp": chrf_pp(outputs, refs),
        "mean_sentence_chrf_pp": statistics.mean(
            chrf_pp([p], [r]) for p, r in zip(outputs, refs, strict=True)
        ),
        "failures": sum(r["failed"] for r in records),
        "mean_latency_ms": statistics.mean(r["latency_ms"] for r in records),
    }


def evaluate(base: Path, run: Path, rows: list[dict]) -> dict:
    # Imports are optional for the rest of the project. No training is performed.
    import torch  # pyright: ignore[reportMissingImports]
    from peft import PeftModel  # pyright: ignore[reportMissingImports]
    from transformers import (  # pyright: ignore[reportMissingImports]
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for matched NF4 evaluation")
    torch.manual_seed(42)
    started = time.perf_counter()
    tok = AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(
        base, local_files_only=True, trust_remote_code=False,
        quantization_config=quant, device_map={"": 0}
    )
    model = PeftModel.from_pretrained(model, run / "adapter", local_files_only=True).eval()
    load_seconds = time.perf_counter() - started
    from contextlib import nullcontext

    results = {}
    for variant in ("base", "adapter"):
        records = []
        torch.cuda.reset_peak_memory_stats()
        adapter_context = model.disable_adapter() if variant == "base" else nullcontext()
        with torch.inference_mode(), adapter_context:
            for row in rows:
                torch.cuda.synchronize()
                start = time.perf_counter()
                output, failure = "", None
                try:
                    prefix = tok.apply_chat_template(
                        [{"role": "system", "content": INSTRUCTION},
                         {"role": "user", "content": row["hu"]}],
                        tokenize=True, add_generation_prompt=True, enable_thinking=False
                    )
                    ids = torch.tensor([prefix], device="cuda:0")
                    generated = model.generate(ids, max_new_tokens=128, do_sample=False,
                                               pad_token_id=tok.pad_token_id)
                    output = tok.decode(
                        generated[0, len(prefix):], skip_special_tokens=True
                    ).strip()
                    if not output:
                        failure = "empty_output"
                except (ValueError, RuntimeError) as exc:
                    failure = type(exc).__name__
                torch.cuda.synchronize()
                records.append({"output": output, "failed": failure is not None,
                                "failure_type": failure,
                                "latency_ms": (time.perf_counter() - start) * 1000})
        results[variant] = {"records": records, "metrics": summarize(rows, records),
                            "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated()}
    versions = {name: importlib.metadata.version(name)
                for name in ("torch", "transformers", "peft", "bitsandbytes", "accelerate")}
    return {"variants": results, "load_seconds": load_seconds,
            "paired_mean_delta": (results["adapter"]["metrics"]["mean_sentence_chrf_pp"]
                                  - results["base"]["metrics"]["mean_sentence_chrf_pp"]),
            "gpu": torch.cuda.get_device_name(0), "versions": versions,
            "platform": platform.platform()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "inventory", "run", "data", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    output = args.output.resolve()
    if output.is_relative_to(repo) and not output.is_relative_to(repo / "artifacts"):
        parser.error("private output must be outside the repository or under ignored artifacts")
    inventory = json.loads(args.inventory.read_bytes())
    verify_base(args.base, inventory)
    rows, saved = load_private(args.data, args.run)
    result = evaluate(args.base, args.run, rows)
    result.update({
        "kind": "experimental_matched_validation_private",
        "model": MODEL, "revision": REVISION, "seed": 42,
        "protocol": {"instruction": INSTRUCTION, "max_new_tokens": 128,
                     "do_sample": False, "quantization": "nf4", "compute": "float16",
                     "enable_thinking": False},
        "validation_sha256": saved["validation_sha256"],
        "adapter_files": saved["adapter_files"],
        "promotable": False,
    })
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
