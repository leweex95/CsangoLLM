# E01 Hungarian evaluation

## Result

The [private Kaggle notebook](https://www.kaggle.com/code/leventecsibi/csango-e01-hungarian-smoke)
version 6 completed on a free Tesla T4. Qwen3 4B leads this small development
set. Recommend it provisionally, with Qwen3 1.7B as the lower-memory fallback.
Neither meets the full selection gate.

| Model | Reviewed accuracy | Automatic checks | Mean latency | Median latency | Peak allocated VRAM | Characters per plain token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-4B-Instruct-2507 | 22/30 | 19/30 | 0.928 s | 0.998 s | 3.746 GiB | 2.237 |
| Qwen3-1.7B | 7/30 | 7/30 | 3.501 s | 1.356 s | 2.425 GiB | 2.237 |
| Emese Csermely | 0/30 | 8/30 | 6.045 s | 7.398 s | 1.576 GiB | 2.806 |

| Reviewed cases | 4B | 1.7B | Csermely |
| --- | ---: | ---: | ---: |
| Grammar | 4/6 | 0/6 | 0/6 |
| Comprehension | 5/6 | 1/6 | 0/6 |
| Semantic preservation | 2/6 | 1/6 | 0/6 |
| Hungarian-to-English translation | 6/6 | 4/6 | 0/6 |
| Instruction following | 5/6 | 1/6 | 0/6 |

## Protocol and limitations

The 30 cases in [hu_eval.py](hu_eval.py) are self-authored. No held-out
Csángó material was accessed. Each model saw identical prompts, one warm-up
and one sampled generation per case. Seeds were 42 plus the zero-based case
index. NF4 double quantization used float16 compute, temperature 0.7,
top-p 0.8, top-k 20, repetition penalty 1.0 and a 128-token cap.
Qwen thinking mode was disabled. Csermely used its published fast tokenizer,
chat template, BOS and EOS IDs 2 and 4. The Qwen models used their own templates.

Latency covers synchronized generation after warm-up and excludes loading.
Peak VRAM is the maximum PyTorch allocated memory during loading or generation.
It excludes other GPU allocations. Characters per token divides total prompt
Unicode code points by total tokens without chat wrappers. This measures
compression on these prompts, not linguistic quality. Token-limit hits were
0, 6 and 17 respectively. Single-run timings vary with output length and GPU load.

Automatic regex checks are diagnostic and can accept unsupported additions or
reject valid alternatives. Manual review required correct meaning and grammar,
preserved facts and negation, a genuine paraphrase when requested, and compliance
with explicit output restrictions. Extra explanations, contradictory additions
and truncated answers failed. The reviewed passing case IDs are recorded in
[hu-review.json](hu-review.json). For 4B, cases 4, 9, 18 and 29 were accepted as
valid alternatives, and case 16 was rejected for merely adding an article.
For Csermely, the eight automatic passes contained extra or contradictory
text and failed the manual rubric.

The sample is small and the review is a single pass. Translation into English
is a proxy for Hungarian comprehension. It does not measure Northern Csángó
fidelity. The previous full-pass smoke gate remains unmet. A proposed follow-up
gate of at least 24/30 and 4/6 per category is also unmet. This threshold was
chosen after the run and needs coordinator agreement before a new evaluation.

## Diagnostic findings

The earlier four-case run used greedy decoding and a 64-token cap. It exposed
incorrect agreement, wrong-language answers and extra text. Qwen3-4B-Instruct-2507
is non-thinking only. Qwen3-1.7B needs `enable_thinking=False`. The expanded run
uses the models' templates and a single sampling configuration. The Csermely
card's tokenizer class could not load without a SentencePiece file, so the
runner loads the published tokenizer JSON and Jinja template directly and
adds BOS as shown in the card. Its remaining long, repetitive responses limit
its suitability here. The run does not establish a general ranking.

## Reproduction and evidence

Run [the notebook](e01_hu_kaggle.ipynb) on a free T4 with Internet enabled.
The [runner](hu_eval.py) pins revisions and records template hashes, EOS IDs,
per-case outputs and timings. Raw outputs stay in the private Kaggle run and
ignored local `artifacts/e01-kaggle-results-v6/`. The SHA-256 of the reviewed
JSON is `bd4535bbeb4de16bcba16688025fafbf6eaf98b2c29bd365911d8e939a8b42ce`.
No model weights are committed. Temporary model caches are removed per model.
