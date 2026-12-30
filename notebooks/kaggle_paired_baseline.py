"""Private Kaggle QLoRA baselines. No held-out test data is read or uploaded.

Run only in a private notebook attached to the private paired dataset.
Without validation, adapters are diagnostic and cannot be promoted.
"""

import gc
import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path

os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["WANDB_DISABLED"] = "true"
subprocess.run(
    [
        sys.executable,
        "-m",
        "pip",
        "install",
        "-q",
        "transformers==4.57.3",
        "peft==0.18.0",
        "bitsandbytes>=0.45,<0.49",
        "accelerate>=1.2,<2",
        "sacrebleu>=2.4,<3",
    ],
    check=True,
)

import torch  # noqa: E402
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig  # noqa: E402

MODELS = {
    "qwen17": ("Qwen/Qwen3-1.7B", "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"),
    "qwen4": ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554"),
}
SELECTED_MODELS = ("qwen17", "qwen4")
EXPECTED_SHA256 = {}
SELECTION_ENABLED = False
OUT = Path("/kaggle/working/csango-paired-baselines")


def read_pairs(path):
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def predict(model, tok, rows, *, base=False):
    """Produce ordered private validation predictions for local paired selection."""
    records = []
    with torch.inference_mode(), model.disable_adapter() if base else nullcontext():
        for row in rows:
            started = time.perf_counter()
            output, failed = "", False
            try:
                messages = [
                    {
                        "role": "system",
                        "content": "Translate standard Hungarian into Northern Csángó. "
                        "Return only the translation.",
                    },
                    {"role": "user", "content": row["hu"]},
                ]
                prefix = tok.apply_chat_template(
                    messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
                )
                ids = torch.tensor([prefix], device="cuda:0")
                generated = model.generate(
                    ids, max_new_tokens=128, do_sample=False, pad_token_id=tok.pad_token_id
                )
                output = tok.decode(
                    generated[0, len(prefix) :], skip_special_tokens=True
                ).strip()
                failed = not bool(output)
            except (ValueError, RuntimeError):
                failed = True
            records.append({
                "output": output, "failed": failed,
                "latency_ms": (time.perf_counter() - started) * 1000,
            })
    return records


def run():
    if not torch.cuda.is_available():
        raise RuntimeError("Free Kaggle GPU accelerator required")
    matches = [p for p in Path("/kaggle/input").rglob("train.jsonl")
               if "csangollm-private-paired-v1" in p.parts]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one mounted private paired dataset")
    data = matches[0].parent
    for split, expected in EXPECTED_SHA256.items():
        if hashlib.sha256((data / (split + ".jsonl")).read_bytes()).hexdigest() != expected:
            raise RuntimeError("Mounted private dataset checksum differs")
    train = read_pairs(data / "train.jsonl")
    valid = read_pairs(data / "validation.jsonl") if (data / "validation.jsonl").exists() else []
    if not train or any(not r.get("hu") or not r.get("cs_text") for r in train + valid):
        raise ValueError("Paired Hungarian and Csángó text required")
    if SELECTION_ENABLED and (not valid or set(EXPECTED_SHA256) != {"train", "validation"}):
        raise ValueError("Selection requires pinned paired validation")
    OUT.mkdir(parents=True, exist_ok=True)
    for key in SELECTED_MODELS:
        model_id, revision = MODELS[key]
        started = time.monotonic()
        torch.manual_seed(42)
        tok = AutoTokenizer.from_pretrained(model_id, revision=revision, trust_remote_code=False)
        if tok.pad_token_id is None:
            tok.pad_token = tok.eos_token
        quant = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16
        )
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            revision=revision,
            quantization_config=quant,
            device_map={"": 0},
            trust_remote_code=False,
        )
        model = prepare_model_for_kbit_training(model)
        model = get_peft_model(
            model,
            LoraConfig(r=8, lora_alpha=16, target_modules="all-linear", task_type="CAUSAL_LM"),
        )
        optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=1e-4)

        def encode(row, tokenizer):
            messages = [
                {
                    "role": "system",
                    "content": "Translate standard Hungarian into Northern Csángó. "
                    "Return only the translation.",
                },
                {"role": "user", "content": row["hu"]},
            ]
            prefix = tokenizer.apply_chat_template(
                messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
            )
            full = tokenizer.apply_chat_template(
                messages + [{"role": "assistant", "content": row["cs_text"]}],
                tokenize=True,
                enable_thinking=False,
            )
            if full[: len(prefix)] != prefix or len(full) > 512 or len(prefix) >= len(full):
                return None
            ids = torch.tensor([full], device="cuda:0")
            labels = ids.clone()
            labels[:, : len(prefix)] = -100
            return ids, labels

        baseline = None
        if SELECTION_ENABLED and key == "qwen17":
            model.eval()
            baseline = predict(model, tok, valid, base=True)
        model.train()
        optimizer.zero_grad()
        losses, skipped, steps = [], 0, 0
        for row in train:
            batch = encode(row, tok)
            if batch is None:
                skipped += 1
                continue
            ids, labels = batch
            loss = model(input_ids=ids, labels=labels).loss
            (loss / 4).backward()
            losses.append(float(loss.detach().cpu()))
            steps += 1
            if steps % 4 == 0:
                optimizer.step()
                optimizer.zero_grad()
        if steps % 4:
            optimizer.step()
            optimizer.zero_grad()
        if not steps:
            raise RuntimeError("No trainable examples")
        scores = []
        model.eval()
        with torch.inference_mode():
            for row in valid:
                messages = [
                    {
                        "role": "system",
                        "content": "Translate standard Hungarian into Northern Csángó. "
                        "Return only the translation.",
                    },
                    {"role": "user", "content": row["hu"]},
                ]
                prefix = tok.apply_chat_template(
                    messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
                )
                ids = torch.tensor([prefix], device="cuda:0")
                generated = model.generate(
                    ids, max_new_tokens=128, do_sample=False, pad_token_id=tok.pad_token_id
                )
                scores.append(
                    tok.decode(generated[0, len(prefix) :], skip_special_tokens=True).strip()
                )
        chrf = None
        if valid:
            from sacrebleu.metrics import CHRF

            chrf = CHRF(word_order=2).corpus_score(scores, [[r["cs_text"] for r in valid]]).score
        target = OUT / key
        model.save_pretrained(target / "adapter")
        tok.save_pretrained(target / "adapter")
        report = {
            "kind": "private_paired_diagnostic",
            "model": model_id,
            "revision": revision,
            "train_count": steps,
            "skipped": skipped,
            "validation_count": len(valid),
            "validation_chrf_plusplus": chrf,
            "promotable": False,
            "mean_train_loss": sum(losses) / len(losses),
            "seconds": time.monotonic() - started,
            "gpu": torch.cuda.get_device_name(0),
        }
        report_path = target / "report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        if SELECTION_ENABLED:
            records = predict(model, tok, valid)
            inventory = {
                p.name: file_sha(p)
                for p in (target / "adapter").iterdir() if p.is_file()
            }
            selection = {
                "schema_version": 1,
                "model": model_id,
                "revision": revision,
                "train_sha256": EXPECTED_SHA256["train"],
                "validation_sha256": EXPECTED_SHA256["validation"],
                "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
                "adapter_files": inventory,
                "records": records,
                "baseline_records": baseline,
            }
            (target / "selection.json").write_text(
                json.dumps(selection, ensure_ascii=False, allow_nan=False), encoding="utf-8"
            )
        del model, optimizer, tok
        gc.collect()
        torch.cuda.empty_cache()


if __name__ == "__main__":
    run()
