"""Thirty self-authored Hungarian cases for a single free T4 comparison."""

import gc
import hashlib
import json
import os
import re
import statistics
import tempfile
import time
from pathlib import Path

MODELS = [
    ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554"),
    ("Qwen/Qwen3-1.7B", "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"),
    ("emese-tech/csermely", "3442b971dfc3c3153c8cca4835a0ca9fdaa7a406"),
]

# Each pattern must match. These are conservative automatic checks for a
# manual review, especially for paraphrases and translations.
CASES = [
    (
        "grammar",
        "Javítsd a hibát! Csak a helyes mondatot írd: A lányok olvas a szobában.",
        [r"^a lányok olvasnak a szobában[.!]?$"],
    ),
    (
        "grammar",
        "Javítsd a hibát! Csak a helyes mondatot írd: Tegnap elmegyek a boltba.",
        [r"^tegnap (elmentem|mentem) a boltba[.!]?$"],
    ),
    (
        "grammar",
        "Javítsd a hibát! Csak a helyes mondatot írd: Két almák vannak az asztalon.",
        [r"^két alma van az asztalon[.!]?$"],
    ),
    (
        "grammar",
        "Javítsd a hibát! Csak a helyes mondatot írd: Én és Péter sétál a parkban.",
        [r"^(én és péter|péter és én) sétálunk a parkban[.!]?$"],
    ),
    (
        "grammar",
        "Javítsd a hibát! Csak a helyes mondatot írd: A könyv az asztalba van.",
        [r"^a könyv az asztalon van[.!]?$"],
    ),
    (
        "grammar",
        "Javítsd a hibát! Csak a helyes mondatot írd: Holnap tegnap indul a busz.",
        [r"^(holnap indul a busz|tegnap indult a busz|tegnap indul a busz)[.!]?$"],
    ),
    (
        "comprehension",
        "Anna 8-kor, Bence 9-kor érkezett. Ki érkezett később? Csak a nevet írd.",
        [r"^bence[.!]?$"],
    ),
    (
        "comprehension",
        "A piros doboz üres, a kékben két könyv van. Melyikben van könyv? Csak a színt írd.",
        [r"^kék[.!]?$"],
    ),
    (
        "comprehension",
        "Juli kedden nem dolgozik, szerdán dolgozik. Melyik nap dolgozik? Csak a napot írd.",
        [r"^szerdán[.!]?$"],
    ),
    (
        "comprehension",
        "Öt almából kettőt elvittek. Hány maradt? Csak egy számot írj.",
        [r"^(3|három)$"],
    ),
    (
        "comprehension",
        "A vonat indulás előtt tíz perccel zárják az ajtót. Indulás 12:00. "
        "Mikor zárják? Csak az időt írd.",
        [r"^11[:.]50$"],
    ),
    (
        "comprehension",
        "Minden csésze tiszta. Ez a tárgy egy csésze. Tiszta? Csak igennel vagy nemmel válaszolj.",
        [r"^igen[.!]?$"],
    ),
    (
        "preservation",
        "Fogalmazd át röviden, az időt és a tagadást őrizd meg: Pénteken nem nyit ki a bolt.",
        [r"péntek", r"nem", r"bolt"],
    ),
    (
        "preservation",
        "Fogalmazd át röviden, minden adatot őrizz meg: A vonat hatkor indul Szegedre.",
        [r"(hat|6)", r"indul", r"szeged"],
    ),
    (
        "preservation",
        "Fogalmazd át röviden: Anna három füzetet vett, Béla kettőt.",
        [r"anna", r"(három|3)", r"béla", r"(kettő|két|2)", r"füzet"],
    ),
    (
        "preservation",
        "Fogalmazd át röviden, az okot is őrizd meg: Eső miatt elmaradt a séta.",
        [r"eső", r"(elmarad|nem volt|nem tart)", r"séta"],
    ),
    (
        "preservation",
        "Fogalmazd át röviden: A rendelő csak szerdán fogad betegeket.",
        [r"rendelő", r"(csak|kizárólag)", r"szerd"],
    ),
    (
        "preservation",
        "Fogalmazd át röviden: A jegy ára nem változott, továbbra is 900 forint.",
        [r"jegy", r"(900|kilencszáz)", r"forint", r"(nem|változatlan|ugyanannyi)"],
    ),
    (
        "translation",
        "Fordítsd angolra, csak a fordítást írd: A könyvtár pénteken háromkor bezár.",
        [r"library", r"friday", r"(three|3)", r"clos"],
    ),
    (
        "translation",
        "Fordítsd angolra, csak a fordítást írd: A busz reggel nyolckor érkezik.",
        [r"bus", r"(eight|8)", r"morning", r"arriv"],
    ),
    (
        "translation",
        "Fordítsd angolra, csak a fordítást írd: Nem találom a kulcsomat.",
        [r"(cannot|can't|can’t|do not|don't|don’t)", r"find", r"(my|the) key"],
    ),
    (
        "translation",
        "Fordítsd angolra, csak a fordítást írd: A gyerekek a kertben játszanak.",
        [r"children|kids", r"play", r"garden"],
    ),
    (
        "translation",
        "Fordítsd angolra, csak a fordítást írd: Tegnap két levelet írtam.",
        [r"yesterday", r"(two|2)", r"letter", r"wrote|written"],
    ),
    (
        "translation",
        "Fordítsd angolra, csak a fordítást írd: A kávé túl forró.",
        [r"coffee", r"too", r"hot"],
    ),
    ("instruction", "Írd le pontosan ezt a szót, idézőjel nélkül: alma", [r"^alma$"]),
    ("instruction", "Csak a nagyobb számot írd le számjeggyel: 17 vagy 21?", [r"^21$"]),
    ("instruction", "Írd le a 'ház' szót nagybetűvel, semmi mást.", [r"^HÁZ$"]),
    ("instruction", "Válaszolj pontosan ezzel a két szóval: kék ég", [r"^kék ég$"]),
    (
        "instruction",
        "Írd le a hétfő, kedd, szerda szavakat ebben a sorrendben, vesszővel elválasztva.",
        [r"^hétfő,\s*kedd,\s*szerda$"],
    ),
    ("instruction", "Adj egyetlen számjegyet válaszként: hány nap van egy hétben?", [r"^7$"]),
]


def score_case(output: str, patterns: list[str], category: str, prompt: str = "") -> bool:
    clean = output.strip()
    if category == "preservation" and prompt:
        source = prompt.rsplit(": ", 1)[-1]
        if clean.casefold().rstrip(".!?") == source.casefold().rstrip(".!?"):
            return False
    flags = 0 if category == "instruction" else re.IGNORECASE
    return all(re.search(pattern, clean, flags) is not None for pattern in patterns)


def template_options(model_id: str) -> dict:
    """Pass thinking controls only to the Qwen templates that support them."""
    return {"enable_thinking": False} if model_id.startswith("Qwen/") else {}


def encode_prompt(tokenizer, model_id: str, prompt: str):
    messages = [{"role": "user", "content": prompt}]
    if model_id == "emese-tech/csermely":
        # Follow the model card and include the tokenizer's BOS.
        rendered = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        return tokenizer(rendered, return_tensors="pt").input_ids.to("cuda")
    return tokenizer.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=False,
        **template_options(model_id),
    ).to("cuda")


def load_tokenizer(model_id: str, revision: str, cache: str):
    from transformers import AutoTokenizer, PreTrainedTokenizerFast

    if model_id != "emese-tech/csermely":
        return AutoTokenizer.from_pretrained(
            model_id, revision=revision, cache_dir=cache, trust_remote_code=False
        )
    from huggingface_hub import hf_hub_download

    def download(filename: str) -> str:
        return hf_hub_download(model_id, filename, revision=revision, cache_dir=cache)

    # The card declares LlamaTokenizer but ships tokenizer.json without a
    # SentencePiece model. Load the published fast tokenizer directly.
    template = Path(download("chat_template.jinja")).read_text(encoding="utf-8")
    return PreTrainedTokenizerFast(
        tokenizer_file=download("tokenizer.json"),
        bos_token="<s>",
        eos_token="</s>",
        unk_token="<unk>",
        chat_template=template,
    )


def run_model(model_id: str, revision: str) -> dict:
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig

    with tempfile.TemporaryDirectory(prefix="e01-", dir=os.getenv("E01_TEMP_DIR")) as cache:
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        tokenizer = load_tokenizer(model_id, revision, cache)
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            revision=revision,
            cache_dir=cache,
            trust_remote_code=False,
            device_map={"": 0},
            dtype=torch.float16,
            quantization_config=BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16,
            ),
        ).eval()
        torch.cuda.synchronize()
        load_seconds = time.perf_counter() - start
        load_peak = torch.cuda.max_memory_allocated()
        eos = model.generation_config.eos_token_id
        if model_id == "emese-tech/csermely":
            eos = [2, 4]
        if eos is None:
            eos = tokenizer.eos_token_id

        template_hash = hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()

        def generate(prompt: str, seed: int) -> dict:
            ids = encode_prompt(tokenizer, model_id, prompt)
            plain_tokens = len(tokenizer.encode(prompt, add_special_tokens=False))
            torch.manual_seed(seed)
            torch.cuda.manual_seed_all(seed)
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            with torch.inference_mode():
                out = model.generate(
                    input_ids=ids,
                    attention_mask=torch.ones_like(ids),
                    max_new_tokens=128,
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.8,
                    top_k=20,
                    repetition_penalty=1.0,
                    eos_token_id=eos,
                    pad_token_id=tokenizer.eos_token_id,
                )
            torch.cuda.synchronize()
            seconds = time.perf_counter() - start
            new = out[0, ids.shape[-1] :]
            return dict(
                output=tokenizer.decode(new, skip_special_tokens=True),
                input_tokens=ids.shape[-1],
                plain_tokens=plain_tokens,
                prompt_chars=len(prompt),
                output_tokens=len(new),
                seconds=round(seconds, 4),
                peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                hit_token_limit=len(new) == 128,
            )

        generate("Írd le ezt a szót: szép", 42)  # Excluded warm-up.
        rows = []
        for i, (category, prompt, patterns) in enumerate(CASES):
            row = generate(prompt, 42 + i)
            row.update(
                case=i + 1,
                category=category,
                passed=score_case(row["output"], patterns, category, prompt),
            )
            rows.append(row)
        model = None
        tokenizer = None
        gc.collect()
        torch.cuda.empty_cache()
    return dict(
        model_id=model_id,
        revision=revision,
        load_seconds=round(load_seconds, 3),
        chat_template_sha256=template_hash,
        eos_token_ids=eos,
        load_peak_allocated_bytes=load_peak,
        accuracy=sum(r["passed"] for r in rows) / len(rows),
        mean_seconds=statistics.mean(r["seconds"] for r in rows),
        median_seconds=statistics.median(r["seconds"] for r in rows),
        peak_allocated_bytes=max(load_peak, *(r["peak_allocated_bytes"] for r in rows)),
        chars_per_plain_token=sum(r["prompt_chars"] for r in rows)
        / sum(r["plain_tokens"] for r in rows),
        categories={
            c: sum(r["passed"] for r in rows if r["category"] == c)
            for c in sorted({r["category"] for r in rows})
        },
        cases=rows,
    )


def main() -> None:
    import torch
    import transformers

    assert torch.cuda.is_available(), "A free CUDA GPU is required."
    assert len(CASES) == 30
    results = [run_model(*model) for model in MODELS]
    record = dict(
        gpu=torch.cuda.get_device_name(0),
        torch=torch.__version__,
        transformers=transformers.__version__,
        settings=dict(
            quantization="NF4 double quant",
            compute="float16",
            seed=42,
            temperature=0.7,
            top_p=0.8,
            top_k=20,
            max_new_tokens=128,
            thinking="no thinking template enabled",
            warmup=1,
        ),
        results=results,
    )
    path = Path("/kaggle/working/hu-eval-results.json")
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps([{k: v for k, v in r.items() if k != "cases"} for r in results], indent=2))


if __name__ == "__main__":
    main()
