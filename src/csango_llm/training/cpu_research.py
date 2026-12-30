"""Run a small offline CPU LoRA experiment on a private V1 research snapshot."""

import argparse
import hashlib
import json
import os
import random
import time
from pathlib import Path


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(dataset: Path, model: Path, output: Path, steps: int, threads: int) -> dict:
    if steps < 1 or threads < 1 or not model.is_dir():
        raise ValueError("local model and positive limits required")
    manifest = json.loads((dataset.parent / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("kind") != "private_weak_research" or manifest["train_sha256"] != digest(
        dataset
    ):
        raise ValueError("research snapshot checksum differs")
    rows = [json.loads(line) for line in dataset.read_text(encoding="utf-8").splitlines() if line]
    if not rows or any(r["split"] != "train" or r["label_strength"] != "weak" for r in rows):
        raise ValueError("expected weakly supervised training rows")
    output.mkdir(parents=True, exist_ok=False)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch  # pyright: ignore[reportMissingImports]
    from peft import LoraConfig, get_peft_model  # pyright: ignore[reportMissingImports]
    from transformers import (  # pyright: ignore[reportMissingImports]
        AutoModelForCausalLM,
        AutoTokenizer,
    )

    start = time.monotonic()
    torch.set_num_threads(threads)
    torch.manual_seed(42)
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    base = AutoModelForCausalLM.from_pretrained(
        model, local_files_only=True, torch_dtype=torch.float32
    )
    base.config.use_cache = False
    net = get_peft_model(
        base,
        LoraConfig(
            r=8,
            lora_alpha=16,
            lora_dropout=0.05,
            target_modules=["q_proj", "v_proj"],
            task_type="CAUSAL_LM",
        ),
    )
    net.train()
    optimizer = torch.optim.AdamW((p for p in net.parameters() if p.requires_grad), lr=0.0002)
    order = list(range(len(rows)))
    random.Random(42).shuffle(order)
    losses = []
    skipped = 0
    for i in order:
        row = rows[i]
        instruction = (
            "Translate standard Hungarian into Northern Csángó. Return only the translation."
        )
        prompt = [
            {"role": "system", "content": instruction},
            {"role": "user", "content": row["hu"]},
        ]
        prefix = tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True)
        answer = [{"role": "assistant", "content": row["cs_text"]}]
        tokens = tokenizer.apply_chat_template(
            prompt + answer, tokenize=True, add_generation_prompt=False
        )
        if tokens[: len(prefix)] != prefix or len(tokens) <= len(prefix) or len(tokens) > 160:
            skipped += 1
            continue
        ids = torch.tensor([tokens], dtype=torch.long)
        labels = ids.clone()
        labels[:, : len(prefix)] = -100
        optimizer.zero_grad(set_to_none=True)
        loss = net(input_ids=ids, labels=labels).loss
        if not torch.isfinite(loss):
            raise ValueError("nonfinite training loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_((p for p in net.parameters() if p.requires_grad), 1.0)
        optimizer.step()
        losses.append(float(loss.detach()))
        if len(losses) >= steps:
            break
    if not losses:
        raise ValueError("no examples fit token budget")
    net.save_pretrained(output / "adapter")
    report = {
        "kind": "exploratory_cpu_lora",
        "seed": 42,
        "steps": len(losses),
        "requested_steps": steps,
        "threads": threads,
        "skipped": skipped,
        "dataset_sha256": digest(dataset),
        "dataset_count": len(rows),
        "base_files": {p.name: digest(p) for p in sorted(model.iterdir()) if p.is_file()},
        "adapter_files": {
            p.name: digest(p) for p in sorted((output / "adapter").iterdir()) if p.is_file()
        },
        "losses": losses,
        "elapsed_seconds": time.monotonic() - start,
        "validation_run": False,
        "test_accessed": False,
        "label_strength": "weak",
    }
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True, help="Local HF causal LM directory")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=24)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be under private research storage")
    report = run(args.dataset, args.model, args.output, args.steps, args.threads)
    print(
        json.dumps({k: report[k] for k in ("kind", "steps", "elapsed_seconds", "validation_run")})
    )


if __name__ == "__main__":
    main()
