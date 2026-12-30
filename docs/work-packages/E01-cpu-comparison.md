# E01 CPU comparison — PARTIAL

## Evidence

The [CPU runner and review workflow](../models/e01-cpu-review.md) compare the
provisional Qwen3 4B and Mistral 7B Instruct v0.3 Q4_K_M checkpoints on the
same 30 self-authored Hungarian prompts. Both completed locally using
llama.cpp b13638, six CPU threads, seed 42 plus case index, and the same sampling
settings. Model, runtime and case hashes were verified before execution.

| Measure | Qwen 4B | Mistral 7B |
| --- | ---: | ---: |
| Automatic checks | 19/30 | 11/30 |
| Assistant review | 21/30 | 5/30 |
| Grammar | 1/6 | 0/6 |
| Comprehension | 6/6 | 1/6 |
| Preservation | 2/6 | 0/6 |
| Translation | 6/6 | 2/6 |
| Instruction | 6/6 | 2/6 |
| Generation time, seconds | 147.875 | 415.016 |

Generation time sums the 30 case durations and excludes startup and warm-up.
The same assistant applied the [existing rubric](../models/hu-benchmark-results.md)
in one unblinded pass per model. These are provisional judgments without
independent human validation. Automatic scores are diagnostic. Raw outputs and
case-level decisions remain in ignored local storage.

## Decision and next action

Qwen remains the provisional selection. Mistral did not meet the existing
Hungarian gate on this development sample. The comparison does not establish
Northern Csángó fidelity or satisfy the full E01 gate. Obtain independent review
and retain the existing selection and quality gates for subsequent evaluation.

## Checks

Focused fixture tests cover request settings, server cleanup, checkpoint
validation and review integrity. The runner performs no downloads. No private
corpus, paid compute or model weights were committed.
