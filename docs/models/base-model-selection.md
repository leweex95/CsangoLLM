# E01 base model selection

## Provisional recommendation

Use **Qwen/Qwen3-4B-Instruct-2507** as the provisional primary and
**Qwen/Qwen3-1.7B** as the memory-constrained fallback. The
[pinned manifest](base_model_manifest.json) records revisions and licenses.
Neither passed the full Hungarian gate. The [30-case report](hu-benchmark-results.md)
records reviewed scores, latency, memory and tokenizer efficiency.
Resolve the remaining grammar and instruction failures with dev-only evidence
before final baselines or training.

## Candidates and rights

The [4B card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) and
[1.7B card](https://huggingface.co/Qwen/Qwen3-1.7B) declare Apache-2.0.
The [Qwen3 announcement](https://qwenlm.github.io/blog/qwen3/) lists Hungarian
support. The 4B instruct checkpoint is non-thinking only. Disable thinking
for 1.7B with `enable_thinking=False`.

[Csermely](https://huggingface.co/emese-tech/csermely) is a Hungarian-adapted
EuroLLM instruct model with a declared Apache-2.0 license and an ungated
checkpoint. Its base card also declares Apache-2.0. It scored 0/30 on the
strict review and is rejected for this pilot. The card warns of weaker
format following. The measured result applies to this prompt set and settings.
Its card suggests temperature 0.2, while the comparison used a common 0.7.
No temperature sweep was performed.

[Gemma 3 4B IT](https://huggingface.co/google/gemma-3-4b-it) requires gated
Google terms acceptance. It was excluded because that acceptance was not
authorized. No access request was made.

Apache-2.0 permits modification and redistribution subject to its conditions.
Retain applicable notices, include the license, mark modifications and carry
forward applicable NOTICE material. See the [license terms](https://www.apache.org/licenses/LICENSE-2.0).
Review adapter distribution and training-data rights separately before release.
No model or data release is authorized here.

## Runtime

The [executable notebook](e01_hu_kaggle.ipynb) and [runner](hu_eval.py)
reproduce the free T4 NF4 comparison. They use pinned model revisions and
temporary caches. No weights are committed or needed on the laptop.
QLoRA is plausible with NF4, float16 compute, gradient checkpointing,
small batches and short sequences. Training memory and throughput remain
unmeasured. Verify free quota, available VRAM and data rights before training.

For CPU inference, [llama.cpp](https://github.com/ggml-org/llama.cpp) supports
GGUF quantization. Convert the selected pinned checkpoint and quantize to
Q4_K_M in approved storage if CPU deployment is needed. The earlier local
download attempts failed and their files were removed. CPU latency and RAM
remain unmeasured.

## Handoff

E05/E06/E08/E09 and F03 may plan against the provisional selection.
Keep the checkpoint and template fixed across variants. Validation and
held-out data rules still apply. The expanded evaluation uses self-authored
development prompts only.
