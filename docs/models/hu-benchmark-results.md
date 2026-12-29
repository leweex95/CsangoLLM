# E01 Hungarian benchmark

## Measured run

The [private Kaggle run, version 2](https://www.kaggle.com/code/leventecsibi/csango-e01-hungarian-smoke)
completed on a Tesla T4 using NF4 with float16 compute, greedy decoding and
at most 64 new tokens per case. Python 3.13.16, PyTorch 2.11.0+cu130 and
Transformers 4.57.3 were reported. Each model ran once in the same process,
4B first. The first generation includes warm-up. Timings are wall-clock
generation times with CUDA synchronization and exclude loading.

| Case | 4B seconds | 1.7B seconds | 4B score | 1.7B score |
| --- | ---: | ---: | ---: | ---: |
| Comprehension | 4.778 | 11.240 | 1 | 1 |
| Grammar | 1.291 | 1.824 | 0 | 0 |
| Paraphrase | 1.781 | 1.571 | 0 | 0 |
| Translation | 1.175 | 2.293 | 1 | 0 |
| Instruction | 1.277 | 4.878 | 0 | 0 |
| Mean | 2.060 | 4.361 | 2/5 | 1/5 |

Manual binary scoring follows the notebook rubric, with paraphrase requiring
a reformulation that preserves the closing time. Both identified Béla,
although the 4B response included an unsupported explanation. Both produced
incorrect grammar. The 4B English translation preserved the library, Friday
and 3 p.m. closing time. The 4B paraphrase copied the source verbatim.
The 1.7B paraphrase corrupted the day. Its translation changed the day and stayed in
Hungarian. Both failed the common-noun instruction. The 4B response listed
city names, and the 1.7B response did not supply three common nouns.

| Resource | 4B | 1.7B |
| --- | ---: | ---: |
| Load seconds | 77.421 | 13.728 |
| Peak allocated GPU memory during load, GiB | 3.746 | 2.425 |
| Peak allocated GPU memory during generation, GiB | 2.552 | 1.300 |

Memory is PyTorch allocated memory, excluding other device allocations.
The benchmark covers four self-authored prompts. Hungarian-to-English
translation is a comprehension proxy and does not establish Csángó fidelity.
Neither model passed the full smoke gate. Retain 4B provisionally for its
better translation result and review dev-only failure cases before final
baselines or training. The 1.7B model remains the memory-constrained fallback.

## Reproduction

Run [the notebook](e01_hu_kaggle.ipynb) with a free GPU and Internet enabled.
It downloads the pinned official checkpoints and writes detailed outputs to
`/kaggle/working/benchmark.json`. Review those outputs manually. The local
copy of this run is in ignored `artifacts/e01-kaggle-results-v2/`.
No model weights or raw generated outputs are included in Git.
