# E01 — PARTIAL

## Selection

Use **Qwen/Qwen3-4B-Instruct-2507** provisionally for E05/E06/E08/E09 and F03.
The [pinned manifest](base_model_manifest.json) records the exact revisions.
The [official card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) describes
a 4.0B multilingual, non-thinking instruct model with 262,144 native context
tokens. The [Qwen3 announcement](https://qwenlm.github.io/blog/qwen3/) lists
Hungarian among supported languages. This is a reason to test, not evidence of
Hungarian translation quality or Northern Csángó competence.

The smaller fallback is [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B).
Its hybrid mode can be disabled with `enable_thinking=False`. Its configuration
allows 40,960 positions, with 32K context advertised in the original release
table. Use a short context for the pilot. Use the same checkpoint revision and
chat template across variants, including the untuned baseline.

## Rights and access

Both official cards identify Apache-2.0. The primary API metadata reports
public, ungated access; the fallback's public file tree exposes its weights and
license. See the [primary license](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/LICENSE),
[fallback license](https://huggingface.co/Qwen/Qwen3-1.7B/blob/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/LICENSE)
and [Apache terms](https://www.apache.org/licenses/LICENSE-2.0).
Apache-2.0 permits use, modification and redistribution subject to its
conditions. On redistribution include the license, retain applicable notices,
mark modified files and carry forward applicable NOTICE material if present.
The license grants no general trademark rights. Review adapter distribution,
base-weight terms and training-data rights separately before any release.
No release or data upload is authorized by this selection.

Downloads require network access and substantial disk space. The primary
official metadata lists about 8.05 GB of BF16 weights. Download only after
owner approval for the transfer, using the pinned revision and an approved
cache outside Git. The owner authorized official downloads for this run.
The local smoke runner uses cached files only. Kaggle downloaded the pinned
checkpoints for the private benchmark.

## Hungarian smoke gate

The three self-authored prompts cover grammatical correction, preservation of
the Friday 15:00 closing time, and exactly three Hungarian common nouns on
separate lines without explanation. Review outputs manually for each criterion.
The correction should use plural agreement (`A gyerekek játszanak a kertben.`).
Pass requires all three criteria. Record outputs, token counts, elapsed time,
revision and reviewer decision in approved local storage. These are development
prompts and contain no held-out corpus.

With Python, PyTorch and Transformers installed and the pinned model and
tokenizer already cached, run from the repository root.

```powershell
python docs/models/hu_smoke.py --tokens-only
python docs/models/hu_smoke.py
python docs/models/hu_smoke.py --fallback
```

The first command measures prompt lengths without loading weights. The runner
uses greedy CPU generation in float32 and prints JSON lines. The completed
[Kaggle benchmark](hu-benchmark-results.md) tested both models on four
self-authored prompts, including comprehension. Neither passed all criteria.
The 4B model preserved the translation meaning and remains the provisional
recommendation. Review failures with additional dev-only evidence before
final baselines or training. Avoid a broad model sweep.

The [executable notebook](e01_hu_kaggle.ipynb) reproduces the GPU run.
The optional [CPU runner](benchmark_hu.py) measures BF16 generation and
sampled process memory from local checkpoint directories. It requires psutil
and has not completed a CPU run. Use the same precision for both models.

## Runtime route

The model card requires Transformers 4.51.0 or newer for Qwen3 support.
Pin the actual working environment in the training receipt after a smoke run;
no dependency lock changes are made here. The card demonstrates
`AutoTokenizer.apply_chat_template` and `AutoModelForCausalLM`.
The inspected local Python environment reports Python 3.11.9, PyTorch 2.9.1,
Transformers 4.57.3, PEFT 0.18.0 and huggingface-hub 0.35.3.
bitsandbytes is absent locally. GPU versions and measurements are recorded
in the benchmark report.

For CPU inference, [llama.cpp](https://github.com/ggml-org/llama.cpp) supports
quantized GGUF workflows. Convert the pinned checkpoint using a compatible
llama.cpp version and quantize to Q4_K_M after approval. Keep the converted
file and its checksum outside Git. A roughly 4-bit weight payload is much
smaller than BF16, but runtime memory also includes metadata, KV cache and
buffers. Start at 2,048 context tokens on the HP laptop. RAM availability,
conversion compatibility, latency and quality remain unmeasured.
After conversion, a compatible llama.cpp build can be checked with
`llama-cli -m <local-q4_k_m.gguf> -c 2048 -ngl 0 -p "Szia!"`.
Use the embedded chat template for chat inference and verify it against the
checkpoint template before comparing outputs.

For training, use an owner-approved free Kaggle GPU session if available.
The [Transformers bitsandbytes guide](https://huggingface.co/docs/transformers/quantization/bitsandbytes)
documents 4-bit NF4 loading and the [PEFT LoRA guide](https://huggingface.co/docs/peft/developer_guides/lora)
documents adapters. On a suitable CUDA GPU, start with 4-bit NF4, gradient
checkpointing, small batches and a short sequence limit. Confirm installed
CUDA, PyTorch, Transformers, PEFT and bitsandbytes versions and available
VRAM before training. A private Kaggle Tesla T4 run completed successfully.
Future quota and GPU availability are unverified. Upload only approved data
after rights review. Stop if free quota
is unavailable; paid compute needs owner approval.

## Handoff

- E05/E06/E08/E09 and F03 can use the provisional manifest for planning.
- Before final baselines or training, resolve the failed Hungarian gate with
  dev-only evidence. Verify environment and data rights before external transfer.
- Local syntax, manifest and CLI checks are recorded in
  [E01](../work-packages/E01.md).
