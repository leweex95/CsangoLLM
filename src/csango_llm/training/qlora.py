"""QLoRA runner for explicitly approved JSONL splits. No model or corpus is bundled."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import json
import math
import random
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from csango_llm.data.processing.normalize import model_text


@dataclass(frozen=True)
class Config:
    model_id: str = "Qwen/Qwen3-4B-Instruct-2507"
    revision: str = "cdbee75f17c01a7cc42f958dc650907174af0554"
    seed: int = 42
    max_length: int = 512
    rank: int = 16
    alpha: int = 32
    dropout: float = 0.05
    learning_rate: float = 0.0001
    batch_size: int = 1
    gradient_accumulation: int = 8
    max_steps: int = 100
    save_steps: int = 25
    synthetic_fraction: float = 0.5

    def validate(self) -> None:
        if not self.model_id or not re.fullmatch(r"[0-9a-f]{40}", self.revision):
            raise ValueError("A model ID and immutable 40-character revision are required")
        if min(self.max_length, self.rank, self.alpha, self.batch_size,
               self.gradient_accumulation, self.max_steps, self.save_steps) < 1:
            raise ValueError("Integer training settings must be positive")
        if not 0 <= self.dropout < 1 or not 0 <= self.synthetic_fraction < 1:
            raise ValueError("Invalid dropout or synthetic fraction")
        if not math.isfinite(self.learning_rate) or self.learning_rate <= 0:
            raise ValueError("Invalid learning rate")


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def load_splits(manifest_path: Path, schema_path: Path, mode: str, config: Config
                ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Validate A02 records, rights declarations, hashes and cross-split groups."""
    from jsonschema import Draft202012Validator

    config.validate()
    if mode not in {"fixture", "authentic", "mixed"}:
        raise ValueError("Unknown training mode")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if set(manifest) != {"version", "purpose", "rights", "files"} or manifest["version"] != 1:
        raise ValueError("Invalid manifest")
    if manifest["purpose"] != ("fixture" if mode == "fixture" else "approved"):
        raise ValueError("Manifest purpose does not match mode")
    if manifest["rights"] != {"train": "allowed", "validation": "allowed"}:
        raise ValueError("Explicit training and validation rights are required")
    if set(manifest["files"]) != {"train", "validation"}:
        raise ValueError("Only train and validation files are accepted")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    splits: dict[str, list[dict[str, Any]]] = {}
    hashes = {}
    seen: dict[str, set[str]] = {"id": set(), "group": set(), "text": set()}
    for split in ("train", "validation"):
        entry = manifest["files"][split]
        if set(entry) != {"path", "sha256"}:
            raise ValueError("Invalid split entry")
        path = (manifest_path.parent / entry["path"]).resolve()
        hashes[split] = sha256(path)
        if hashes[split] != entry["sha256"]:
            raise ValueError(f"{split} checksum mismatch")
        rows = []
        current: dict[str, set[str]] = {"id": set(), "group": set(), "text": set()}
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if not validator.is_valid(row):
                raise ValueError(f"Invalid A02 record in {split}")
            if row["split"] != split or row["quality_status"] != "accepted":
                raise ValueError(f"Invalid split or quality in {split}")
            if row["target_origin"] not in {"attested", "synthetic"}:
                raise ValueError("Target origin must be attested or synthetic")
            if mode == "fixture" and (row["target_origin"] != "synthetic"
                                      or row["provenance_type"] != "synthetic"):
                raise ValueError("Fixture mode accepts synthetic records only")
            if mode == "authentic" and (row["target_origin"] != "attested"
                                        or row["provenance_type"] != "attested"):
                raise ValueError("Authentic mode accepts attested targets only")
            if split == "validation" and mode != "fixture" and row["target_origin"] != "attested":
                raise ValueError("Non-fixture validation requires attested targets")
            # B05 must resolve reviewed editorial additions before release. Never
            # guess their meaning at the training boundary. Keep raw evidence intact.
            row = {**row, "hu": model_text(row["hu"]), "cs_text": model_text(row["cs_text"])}
            if row["id"] in current["id"]:
                raise ValueError("Duplicate record ID")
            current["id"].add(row["id"])
            for key in ("document_group", "speaker_group"):
                if row[key]:
                    current["group"].add(key + ":" + row[key])
            current["text"].update(normalized(row[key]) for key in ("hu", "cs_text"))
            rows.append(row)
        if not rows:
            raise ValueError(f"Empty {split} split")
        if any(seen[key] & current[key] for key in seen):
            raise ValueError("Cross-split ID, group or text leakage")
        for key in seen:
            seen[key].update(current[key])
        splits[split] = rows
    train = splits["train"]
    if mode == "mixed":
        authentic = [r for r in train if r["target_origin"] == "attested"]
        synthetic = [r for r in train if r["target_origin"] == "synthetic"]
        if not authentic:
            raise ValueError("Mixed mode requires authentic training records")
        count = round(len(authentic) * config.synthetic_fraction / (1 - config.synthetic_fraction))
        if count > len(synthetic):
            raise ValueError("Insufficient synthetic rows for requested ratio")
        train = authentic + random.Random(config.seed).sample(synthetic, count)
        random.Random(config.seed).shuffle(train)
    return train, splits["validation"], {
        "manifest_sha256": sha256(manifest_path), "schema_sha256": sha256(schema_path),
        "split_sha256": hashes, "train_count": len(train),
        "validation_count": len(splits["validation"]), "purpose": manifest["purpose"],
    }


def messages(text: str, target: str | None = None) -> list[dict[str, str]]:
    text = model_text(text)
    if target is not None:
        target = model_text(target)
    result = [
        {"role": "system", "content": "Translate standard Hungarian into Northern Csángó. "
                                     "Return only the translation."},
        {"role": "user", "content": text},
    ]
    if target is not None:
        result.append({"role": "assistant", "content": target})
    return result


def encode_pair(tokenizer: Any, row: dict[str, Any], max_length: int
                ) -> dict[str, list[int]] | None:
    options = dict(tokenize=True, enable_thinking=False)
    prefix = tokenizer.apply_chat_template(messages(row["hu"]), add_generation_prompt=True,
                                           **options)
    tokens = tokenizer.apply_chat_template(messages(row["hu"], row["cs_text"]),
                                          add_generation_prompt=False, **options)
    if tokens[:len(prefix)] != prefix or len(tokens) <= len(prefix):
        raise ValueError("Chat template does not support exact target masking")
    if len(tokens) > max_length:
        return None
    return {"input_ids": tokens, "attention_mask": [1] * len(tokens),
            "labels": [-100] * len(prefix) + tokens[len(prefix):]}


def encode_split(tokenizer: Any, rows: list[dict[str, Any]], max_length: int
                 ) -> tuple[list[dict[str, list[int]]], dict[str, int]]:
    encoded = []
    for row in rows:
        item = encode_pair(tokenizer, row, max_length)
        if item is not None:
            encoded.append(item)
    if not encoded:
        raise ValueError("No examples fit the sequence limit")
    return encoded, {"kept": len(encoded), "overlength": len(rows) - len(encoded),
                     "max_tokens": max(len(r["input_ids"]) for r in encoded)}


def collate(rows: list[dict[str, list[int]]], pad: int) -> dict[str, Any]:
    import torch  # pyright: ignore[reportMissingImports]

    length = max(len(row["input_ids"]) for row in rows)
    values = {}
    for key, fill in (("input_ids", pad), ("attention_mask", 0), ("labels", -100)):
        values[key] = torch.tensor([row[key] + [fill] * (length - len(row[key]))
                                    for row in rows], dtype=torch.long)
    return values


def adapter_hash(model: Any) -> str:
    digest = hashlib.sha256()
    for name, parameter in sorted(model.named_parameters()):
        if parameter.requires_grad:
            digest.update(name.encode())
            digest.update(parameter.detach().float().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def versions() -> dict[str, str]:
    result = {}
    for package in ("torch", "transformers", "peft", "bitsandbytes", "accelerate", "jsonschema"):
        result[package] = importlib.metadata.version(package)
    return result


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")


def run(config: Config, manifest: Path, schema: Path, output: Path, mode: str,
        resume: Path | None = None, smoke: bool = False) -> dict[str, Any]:
    import torch  # pyright: ignore[reportMissingImports]
    from peft import (  # pyright: ignore[reportMissingImports]
        LoraConfig,
        PeftModel,
        get_peft_model,
        prepare_model_for_kbit_training,
    )
    from transformers import (  # pyright: ignore[reportMissingImports]
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    config.validate()
    if smoke and (mode != "fixture" or config.max_steps > 2 or config.max_length > 256):
        raise ValueError("Smoke requires fixture mode, at most two steps and 256 tokens")
    train, validation, data_info = load_splits(manifest, schema, mode, config)
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required for NF4 QLoRA")
    if smoke and "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Smoke requires a Tesla T4 on CUDA device 0")
    identity = {"config": asdict(config), "data": data_info, "mode": mode,
                "runner_sha256": sha256(Path(__file__))}
    output.mkdir(parents=True, exist_ok=True)
    identity_path = output / "run_identity.json"
    if resume:
        if not identity_path.exists() or json.loads(identity_path.read_text("utf-8")) != identity:
            raise ValueError("Resume identity mismatch")
    elif identity_path.exists():
        raise ValueError("Output already contains a run; use a new directory or resume")
    write_json(identity_path, identity)
    set_seed(config.seed)
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(config.model_id, revision=config.revision,
                                              trust_remote_code=False)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    encoded, train_diag = encode_split(tokenizer, train, config.max_length)
    valid, valid_diag = encode_split(tokenizer, validation, config.max_length)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=torch.float16)

    def load_base() -> Any:
        return AutoModelForCausalLM.from_pretrained(
            config.model_id, revision=config.revision, quantization_config=quant,
            device_map={"": 0}, torch_dtype=torch.float16, trust_remote_code=False)

    base = load_base()
    base.config.use_cache = False
    base = prepare_model_for_kbit_training(base, gradient_checkpointing_kwargs={
        "use_reentrant": False})
    model = get_peft_model(base, LoraConfig(
        r=config.rank, lora_alpha=config.alpha, lora_dropout=config.dropout,
        target_modules="all-linear", bias="none", task_type="CAUSAL_LM"))
    before = adapter_hash(model)
    args = TrainingArguments(
        output_dir=str(output / "checkpoints"), seed=config.seed, data_seed=config.seed,
        per_device_train_batch_size=config.batch_size, per_device_eval_batch_size=1,
        gradient_accumulation_steps=config.gradient_accumulation, max_steps=config.max_steps,
        learning_rate=config.learning_rate, fp16=True, bf16=False, optim="adamw_torch",
        gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        save_strategy="steps", save_steps=config.save_steps, save_total_limit=2,
        logging_steps=1, logging_nan_inf_filter=False, report_to=[], remove_unused_columns=False,
        disable_tqdm=True,
        dataloader_num_workers=0, save_safetensors=True)
    trainer = Trainer(model=model, args=args, train_dataset=encoded, eval_dataset=valid,
                      data_collator=lambda rows: collate(rows, tokenizer.pad_token_id))
    result = trainer.train(resume_from_checkpoint=str(resume) if resume else None)
    losses = [float(entry["loss"]) for entry in trainer.state.log_history if "loss" in entry]
    if (not losses or not all(math.isfinite(x) for x in losses)
            or not math.isfinite(result.training_loss)):
        raise RuntimeError("Non-finite or missing training loss")
    after = adapter_hash(model)
    if before == after:
        raise RuntimeError("Adapter parameters did not update")
    validation_loss = float(trainer.evaluate()["eval_loss"])
    if not math.isfinite(validation_loss):
        raise RuntimeError("Non-finite validation loss")
    export = output / "adapter"
    model.save_pretrained(str(export), safe_serialization=True)
    tokenizer.save_pretrained(str(export))
    checkpoint = output / "checkpoints" / f"checkpoint-{trainer.state.global_step}"
    if not (checkpoint / "adapter_model.safetensors").exists():
        raise RuntimeError("Final checkpoint missing; use save_steps dividing max_steps")
    peak_alloc = torch.cuda.max_memory_allocated()
    peak_reserved = torch.cuda.max_memory_reserved()
    gpu = torch.cuda.get_device_name(0)
    del trainer, model, base
    gc.collect()
    torch.cuda.empty_cache()
    reloaded = PeftModel.from_pretrained(load_base(), str(checkpoint), is_trainable=False)
    reloaded.eval()
    inputs = tokenizer.apply_chat_template(messages(validation[0]["hu"]), tokenize=True,
                                           add_generation_prompt=True, enable_thinking=False,
                                           return_tensors="pt").to("cuda:0")
    with torch.inference_mode():
        generated = reloaded.generate(inputs, max_new_tokens=24, do_sample=False,
                                      pad_token_id=tokenizer.pad_token_id)
    if generated.shape[1] <= inputs.shape[1]:
        raise RuntimeError("Reloaded checkpoint produced no tokens")
    peak_alloc = max(peak_alloc, torch.cuda.max_memory_allocated())
    peak_reserved = max(peak_reserved, torch.cuda.max_memory_reserved())
    files = {str(p.relative_to(export)).replace("\\", "/"): sha256(p)
             for p in export.rglob("*") if p.is_file()}
    report = {
        "identity": identity, "versions": versions(), "gpu": gpu,
        "cuda": torch.version.cuda, "elapsed_seconds": round(time.perf_counter() - started, 3),
        "peak_allocated_bytes": peak_alloc, "peak_reserved_bytes": peak_reserved,
        "train_diagnostics": train_diag, "validation_diagnostics": valid_diag,
        "losses": losses, "training_loss": result.training_loss, "validation_loss": validation_loss,
        "adapter_updated": before != after, "checkpoint_reloaded": True,
        "inference_new_tokens": int(generated.shape[1] - inputs.shape[1]),
        "export_sha256": files,
        "checkpoint_sha256": {p.name: sha256(p) for p in checkpoint.iterdir() if p.is_file()},
    }
    write_json(output / "training_report.json", report)
    return report


def make_fixture(directory: Path) -> Path:
    """Create self-authored placeholders, with no claim of Csángó authenticity."""
    directory.mkdir(parents=True, exist_ok=True)
    examples = {
        "train": [
            ("A lámpa világít.", "A fény ég."),
            ("A kertben esik az eső.", "Eső hull a kertre."),
            ("A könyv az asztalon van.", "Az asztalon fekszik a könyv."),
            ("A busz reggel indul.", "Reggel indul a busz."),
        ],
        "validation": [
            ("A madár az ágon ül.", "Az ágon ül a madár."),
            ("A pohár megtelt vízzel.", "Víz van a teli pohárban."),
        ],
    }
    files = {}
    for split, pairs in examples.items():
        path = directory / f"{split}.jsonl"
        records = []
        for i, (hu, target) in enumerate(pairs):
            key = f"self-authored-{split}-{i}"
            records.append({
                "id": key, "schema_version": "1.0.0", "source_id": "self-authored-fixture",
                "source_locator": key, "lineage": [], "rights_ref": "self-authored-fixture",
                "language": "hu", "dialect": None, "settlement": None,
                "provenance_type": "synthetic", "document_group": key, "speaker_group": None,
                "quality_status": "accepted", "hu": hu, "cs_raw": target, "cs_text": target,
                "target_origin": "synthetic", "source_origin": "synthetic", "split": split,
                "confidence": "unknown", "normalization_version": "fixture-v1",
            })
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                        encoding="utf-8")
        files[split] = {"path": path.name, "sha256": sha256(path)}
    manifest = directory / "manifest.json"
    write_json(manifest, {"version": 1, "purpose": "fixture",
                          "rights": {"train": "allowed", "validation": "allowed"}, "files": files})
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--make-fixture", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--schema", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--mode", choices=("fixture", "authentic", "mixed"), default="fixture")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.make_fixture:
        print(make_fixture(args.make_fixture))
        return
    if not all((args.manifest, args.schema, args.output)):
        parser.error("--manifest, --schema and --output are required")
    config = Config(**json.loads(args.config.read_text("utf-8"))) if args.config else Config()
    if args.smoke and not args.config:
        config = Config(max_length=256, rank=8, alpha=16, dropout=0,
                        gradient_accumulation=1, max_steps=2, save_steps=1)
    report = run(config, args.manifest, args.schema, args.output, args.mode,
                 args.resume, args.smoke)
    print(json.dumps({key: report[key] for key in (
        "gpu", "elapsed_seconds", "peak_allocated_bytes", "peak_reserved_bytes",
        "training_loss", "validation_loss", "adapter_updated", "checkpoint_reloaded",
        "inference_new_tokens")}, indent=2))


if __name__ == "__main__":
    main()
