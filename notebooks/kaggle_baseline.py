"""Private Kaggle GPU smoke baseline using self-authored synthetic paraphrases.

These are Hungarian paraphrases, not attested Csángó translations.
"""

import json
import os
import subprocess
import sys
import time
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
TRAIN = [
    ("A kertben esik az eső.", "Eső esik a kertben."),
    ("A lámpa világít.", "Világít a lámpa."),
    ("A busz reggel indul.", "Reggel indul a busz."),
    ("A könyv az asztalon van.", "Az asztalon van a könyv."),
    ("A madár az ágon ül.", "Az ágon ül a madár."),
    ("A gyerek vizet iszik.", "Vizet iszik a gyerek."),
    ("A kapu nyitva van.", "Nyitva van a kapu."),
    ("A vonat este érkezik.", "Este érkezik a vonat."),
]
VALID = [
    ("A hó csendben hullik.", "Csendben hullik a hó."),
    ("A kutya a ház előtt fekszik.", "A ház előtt fekszik a kutya."),
]


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle GPU accelerator required")
    root = Path("/kaggle/working/csango-synthetic-baseline")
    root.mkdir(exist_ok=True)
    for key, (model_id, revision) in MODELS.items():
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

        def encode(source, target=None, tok=tok):
            messages = [
                {"role": "system", "content": "Rephrase the Hungarian sentence."},
                {"role": "user", "content": source},
            ]
            prefix = tok.apply_chat_template(
                messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
            )
            if target is None:
                return torch.tensor([prefix], device="cuda:0")
            full = tok.apply_chat_template(
                messages + [{"role": "assistant", "content": target}],
                tokenize=True,
                enable_thinking=False,
            )
            ids = torch.tensor([full], device="cuda:0")
            labels = ids.clone()
            labels[:, : len(prefix)] = -100
            return ids, labels

        model.train()
        losses = []
        for source, target in TRAIN:
            ids, labels = encode(source, target)
            optimizer.zero_grad()
            loss = model(input_ids=ids, labels=labels).loss
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach().cpu()))
        model.eval()
        from difflib import SequenceMatcher

        scores = []
        with torch.inference_mode():
            for source, target in VALID:
                ids = encode(source)
                out = model.generate(
                    ids, max_new_tokens=48, do_sample=False, pad_token_id=tok.pad_token_id
                )
                prediction = tok.decode(out[0, ids.shape[1] :], skip_special_tokens=True).strip()
                scores.append(SequenceMatcher(None, prediction, target).ratio())
        outdir = root / key
        model.save_pretrained(outdir / "adapter")
        tok.save_pretrained(outdir / "adapter")
        report = {
            "kind": "synthetic_gpu_smoke",
            "base_model": model_id,
            "revision": revision,
            "train_count": len(TRAIN),
            "validation_count": len(VALID),
            "validation_character_similarity": sum(scores) / len(scores),
            "loss": losses,
            "gpu": torch.cuda.get_device_name(0),
            "elapsed_seconds": time.monotonic() - started,
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        }
        (outdir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        del model, optimizer
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
