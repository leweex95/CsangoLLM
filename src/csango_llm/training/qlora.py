"""Train a QLoRA adapter from explicitly authorized, frozen releases."""
# pyright: reportMissingImports=false

from __future__ import annotations

import argparse
import json
import platform
import time
from pathlib import Path
from typing import Any

from contracts.validate import check

from .data import check_isolation, encode, mix, read_release, sha256

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"


def dump(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def prepare(args: argparse.Namespace) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    # Authorization is a local steward record, bound to exact manifest bytes.
    rights = json.loads(args.rights.read_text(encoding="utf-8"))
    for action, digest in [("train", args.train_sha), ("validation", args.validation_sha)]:
        entry = rights.get(action, {})
        if entry.get("allowed") is not True or not entry.get("evidence") or entry.get(
            "manifest_sha256"
        ) != digest:
            raise ValueError(f"missing documented {action} authorization")
    train = read_release(args.train, args.train_sha, "train")
    validation = read_release(args.validation, args.validation_sha, "validation")
    check_isolation(train, validation)
    if args.synthetic:
        entry = rights.get("synthetic", {})
        if entry.get("allowed") is not True or not entry.get("evidence") or entry.get(
            "manifest_sha256"
        ) != args.synthetic_sha:
            raise ValueError("missing documented synthetic authorization")
        synthetic = read_release(args.synthetic, args.synthetic_sha, "train", synthetic=True)
        allowed = {r["id"] for r in train}
        if any(not set(r["parent_ids"]).issubset(allowed) for r in synthetic):
            raise ValueError("synthetic parent outside authentic train release")
        check_isolation(synthetic, validation)
    else:
        synthetic = []
    return mix(train, synthetic, args.synthetic_fraction, args.seed), validation


def train(args: argparse.Namespace) -> None:
    import bitsandbytes
    import peft
    import torch
    import transformers
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    rights = json.loads(args.rights.read_text(encoding="utf-8"))
    gate = rights.get("model_gate", {})
    if gate.get("allowed") is not True or not gate.get("evidence") or gate.get(
        "revision"
    ) != REVISION:
        raise ValueError("pinned model requires documented E01 gate approval")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required; use the Kaggle notebook for training")
    set_seed(args.seed)
    train_rows, validation_rows = prepare(args)
    config = {
        "model": MODEL, "revision": REVISION, "seed": args.seed, "max_length": args.max_length,
        "rank": 16, "alpha": 32, "learning_rate": 0.0001, "batch_size": 1,
        "gradient_accumulation": 8, "epochs": args.epochs,
        "synthetic_fraction": args.synthetic_fraction, "train_sha": args.train_sha,
        "validation_sha": args.validation_sha, "synthetic_sha": args.synthetic_sha,
    }
    fingerprint = sha256(json.dumps(config, sort_keys=True).encode())
    args.output.mkdir(parents=True, exist_ok=True)
    identity = args.output / "configuration.json"
    if identity.exists():
        if not args.resume or json.loads(identity.read_text(encoding="utf-8")) != config:
            raise ValueError("existing output requires matching configuration and resume")
    elif args.resume or any(args.output.iterdir()):
        raise ValueError("resume requires a matching prior configuration; output must be empty")
    else:
        dump(identity, config)
    if args.resume and not Path(args.resume).resolve().is_relative_to(
        (args.output / "checkpoints").resolve()
    ):
        raise ValueError("resume checkpoint must be inside the run directory")
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, trust_remote_code=False)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    def format_rows(rows: list[dict[str, Any]]) -> list[dict[str, list[int]]]:
        # Fail explicitly instead of silently truncating targets or discarding examples.
        return [encode(row, tokenizer, args.max_length) for row in rows]

    train_data, validation_data = format_rows(train_rows), format_rows(validation_rows)
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REVISION, quantization_config=quant, device_map={"": 0},
        trust_remote_code=False, dtype=dtype,
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj",
                        "down_proj"],
    ))

    def collate(examples: list[dict[str, list[int]]]) -> dict[str, Any]:
        length = max(len(e["input_ids"]) for e in examples)
        pads = {"input_ids": tokenizer.pad_token_id, "attention_mask": 0, "labels": -100}
        return {key: torch.tensor([e[key] + [pad] * (length - len(e[key])) for e in examples])
                for key, pad in pads.items()}

    training_args = TrainingArguments(
        output_dir=str(args.output / "checkpoints"), num_train_epochs=args.epochs,
        per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=8, learning_rate=0.0001, gradient_checkpointing=True,
        bf16=dtype == torch.bfloat16, fp16=dtype == torch.float16,
        seed=args.seed, data_seed=args.seed, eval_strategy="epoch", save_strategy="epoch",
        save_total_limit=2, logging_steps=10, report_to="none",
    )
    trainer = Trainer(model=model, args=training_args, train_dataset=train_data,
                      eval_dataset=validation_data, data_collator=collate)
    trainer.train(resume_from_checkpoint=args.resume or None)
    adapter = args.output / "adapter"
    trainer.save_model(str(adapter))
    tokenizer.save_pretrained(adapter)
    hashes = {str(p.relative_to(adapter)): sha256(p.read_bytes())
              for p in sorted(adapter.rglob("*")) if p.is_file()}
    run = {"schema_version": "1.0.0", "run_id": args.run_id, "model_id": MODEL,
           "model_version": REVISION, "config": json.dumps(config, sort_keys=True),
           "dataset_version": args.train_sha, "split": "train",
           "limitations": ["QLoRA adapter requires the pinned base; linguistic quality unverified"]}
    if check("model_run", run):
        raise ValueError("invalid model run")
    dump(args.output / "model_run.json", run)
    dump(args.output / "runtime.json", {
        "configuration_sha256": fingerprint, "adapter_sha256": hashes,
        "elapsed_seconds": time.perf_counter() - start,
        "peak_cuda_bytes": torch.cuda.max_memory_allocated(),
        "gpu": torch.cuda.get_device_name(0), "python": platform.python_version(),
        "torch": torch.__version__, "transformers": transformers.__version__,
        "peft": peft.__version__, "bitsandbytes": bitsandbytes.__version__,
        "train_examples": len(train_rows), "validation_examples": len(validation_rows),
        "max_train_tokens": max(len(r["input_ids"]) for r in train_data),
        "max_validation_tokens": max(len(r["input_ids"]) for r in validation_data),
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "validation", "rights", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("train-sha", "validation-sha", "run-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--synthetic", type=Path)
    parser.add_argument("--synthetic-sha")
    parser.add_argument("--synthetic-fraction", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-length", type=int, default=768)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--resume", help="Path to a matching checkpoint")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.max_length < 1 or args.epochs <= 0 or bool(args.synthetic) != bool(args.synthetic_sha):
        parser.error("invalid length, epochs, or synthetic manifest arguments")
    if args.dry_run:
        train_rows, validation_rows = prepare(args)
        print(json.dumps({"mode": "dry-run", "train": len(train_rows),
                          "validation": len(validation_rows)}))
    else:
        train(args)


if __name__ == "__main__":
    main()
