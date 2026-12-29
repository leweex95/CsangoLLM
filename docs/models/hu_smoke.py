"""Dev-only Hungarian smoke test. Requires a cached pinned checkpoint."""

import argparse
import json
import time
from pathlib import Path

PROMPTS = [
    (
        "grammar",
        "Javítsd a mondat nyelvtani hibáját. Csak a javított mondatot írd: "
        "A gyerekek játszik a kertben.",
    ),
    (
        "meaning",
        "Fogalmazd át röviden, az időpontot megőrizve: "
        "A könyvtár pénteken délután háromkor bezár.",
    ),
    (
        "instruction",
        "Sorolj fel pontosan három magyar köznevet, mindegyiket külön sorban. "
        "Ne írj magyarázatot.",
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fallback", action="store_true")
    parser.add_argument("--tokens-only", action="store_true")
    args = parser.parse_args()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    manifest_path = Path(__file__).with_name("base_model_manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    model_info = manifest["fallback" if args.fallback else "primary"]
    options = dict(revision=model_info["revision"], local_files_only=True, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(model_info["model_id"], **options)
    model = None
    if not args.tokens_only:
        model = AutoModelForCausalLM.from_pretrained(
            model_info["model_id"], torch_dtype=torch.float32, **options
        ).eval()
    for label, prompt in PROMPTS:
        ids = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=True, add_generation_prompt=True, enable_thinking=False,
            return_tensors="pt",
        )
        result = {"case": label, "input_tokens": ids.shape[-1]}
        if model is not None:
            start = time.monotonic()
            with torch.inference_mode():
                output = model.generate(
                    input_ids=ids, attention_mask=torch.ones_like(ids),
                    max_new_tokens=96, do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )
            result.update(
                output=tokenizer.decode(output[0, ids.shape[-1]:], skip_special_tokens=True),
                output_tokens=output.shape[-1] - ids.shape[-1],
                elapsed_seconds=round(time.monotonic() - start, 2),
            )
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
