"""Dev-only CPU benchmark for locally downloaded, pinned E01 checkpoints."""

import argparse
import json
import platform
import threading
import time
from pathlib import Path

CASES = [
    ("comprehension", "A mondat alapján válaszolj röviden. Anna hétfőn érkezett, Béla kedden. "
     "Ki érkezett később?"),
    ("grammar", "Javítsd a mondat nyelvtani hibáját. Csak a javított mondatot írd: "
     "A gyerekek játszik a kertben."),
    ("translation", "Fordítsd angolra, csak a fordítást írd: "
     "A könyvtár pénteken délután háromkor bezár."),
    ("instruction", "Sorolj fel pontosan három magyar köznevet, mindegyiket külön sorban. "
     "Ne írj magyarázatot."),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["primary", "fallback"], required=True)
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    import psutil
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    manifest = json.loads(Path(__file__).with_name("base_model_manifest.json").read_text(
        encoding="utf-8"
    ))
    info = manifest[args.model]
    torch.set_num_threads(4)
    process = psutil.Process()
    stop = threading.Event()
    peak = [process.memory_info().rss]

    def sample_memory() -> None:
        while not stop.wait(0.05):
            peak[0] = max(peak[0], process.memory_info().rss)

    sampler = threading.Thread(target=sample_memory, daemon=True)
    sampler.start()
    try:
        start = time.monotonic()
        tokenizer = AutoTokenizer.from_pretrained(
            args.path, local_files_only=True, trust_remote_code=False
        )
        model = AutoModelForCausalLM.from_pretrained(
            args.path, local_files_only=True, trust_remote_code=False,
            torch_dtype=torch.bfloat16, low_cpu_mem_usage=True,
        ).eval()
        load_seconds = time.monotonic() - start
        results = []
        for label, prompt in CASES:
            ids = tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}], tokenize=True,
                add_generation_prompt=True, enable_thinking=False, return_tensors="pt",
            )
            start = time.monotonic()
            with torch.inference_mode():
                output = model.generate(
                    input_ids=ids, attention_mask=torch.ones_like(ids),
                    max_new_tokens=64, do_sample=False, pad_token_id=tokenizer.eos_token_id,
                )
            elapsed = time.monotonic() - start
            new_ids = output[0, ids.shape[-1]:]
            results.append({
                "case": label, "input_tokens": ids.shape[-1],
                "output_tokens": len(new_ids), "seconds": round(elapsed, 3),
                "output": tokenizer.decode(new_ids, skip_special_tokens=True),
            })
    finally:
        stop.set()
        sampler.join()
    peak[0] = max(peak[0], process.memory_info().rss)
    record = {
        "model_id": info["model_id"], "revision": info["revision"],
        "device": "cpu", "dtype": "bfloat16", "threads": 4,
        "python": platform.python_version(), "torch": torch.__version__,
        "transformers": transformers.__version__, "load_seconds": round(load_seconds, 3),
        "sampled_peak_rss_bytes": peak[0], "cases": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
