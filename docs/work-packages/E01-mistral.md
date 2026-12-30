# E01 Mistral candidate — PARTIAL

## Scope and evidence

The [Mistral-7B-Instruct-v0.3 model card](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3/tree/d537764226fbe39c85328238895914e5b6a98116)
declares Apache-2.0. The comparison pins that revision and reuses the 30
self-authored Hungarian prompts, scoring rules and NF4 sampling protocol in
[hu_eval.py](../models/hu_eval.py). The reviewed Qwen 4B baseline is 22/30 in
[hu-review.json](../models/hu-review.json). Mistral has no measured score yet.
Neither this proxy nor the Hutsul study establishes Northern Csángó fidelity.

## Running and reviewing

On an available free CUDA GPU, with no other heavy job running, run from a
checkout with the E01 ML dependencies installed. The runner downloads the public
checkpoint into temporary storage. Use a new file under ignored `artifacts/`.

```text
python docs/models/hu_mistral.py --run-on-free-cuda --output artifacts/e01-mistral.json
python docs/models/hu_mistral.py --summarize artifacts/e01-mistral.json
python docs/models/hu_mistral.py --summarize artifacts/e01-mistral.json --reviewed-passing-ids artifacts/e01-mistral-review.json
```

Review all outputs against the same rubric in [the E01 results](../models/hu-benchmark-results.md).
The optional review file is a JSON list of one-based passing case IDs. Report
aggregates only. Keep generated outputs local and uncommitted. Automatic regex
scores are diagnostic and cannot establish selection. A free GPU run and manual
review remain pending. No checkpoint, paid service or restricted data was used
for this implementation. The official [hardware guidance](https://docs.mistral.ai/models/mistral-7b-0-3)
lists about 20 GB BF16 GPU RAM. Local free CUDA capacity was not established.

## Checks and next action

Fixture tests exercise checkpoint identity, case alignment, score consistency
and reviewed ID validation. Run the comparison only when free compute is available,
then review the candidate and compare with the baseline. Retain the current
provisional selection until the existing E01 gates are satisfied.
