# ML reproducibility audit

The [Kaggle diagnostic audit](g02-kaggle-diagnostics.md) reconciles the saved
weak validation evidence. G02 remains partial pending formal E10 evidence.

G02 is **partial**. The helper verifies supplied local artifacts and reports
unresolved checks. No authorized real training run or final benchmark has been
verified here. A passing fixture is not evidence of model quality or release
permission.

## Run locally

```sh
python -m csango_llm.evaluation.reproducibility TRAINING_REPORT.json \
  BENCHMARK.json EVIDENCE.json ADAPTER_DIRECTORY ml_audit.json --variant mixed
```

The output must be new. Use only authorized local artifacts. The helper hashes
export files, checks the QLoRA identity, recorded runtime and loss evidence,
reconciles stored benchmark counts, scores, latency and paired chrF++ deltas,
and checks selection and seal evidence. It does not open corpus splits,
load weights, rerun inference or retrain. It reports non-improvement explicitly.
Keep real reports and evidence in approved private storage.

## Evidence supplied by the custodian

Provide a JSON object with the following fields. Hashes are lowercase SHA-256
unless noted otherwise.

- `code_commit` is the 40-character code commit. `runner_sha256` must match
  the training identity. Verify that the commit contains that runner.
- `training_manifest_sha256` and `validation_sha256` must match the
  training identity. Confirm the frozen split provenance independently.
- `benchmark_manifest_sha256` is the independently recorded E03 manifest
  hash. `protocol` is the exact frozen protocol object, whose canonical
  JSON hash must match the benchmark.
- `adapter_reference` matches the benchmark model configuration.
  `adapter_export_sha256` is the canonical JSON hash of the training
  report's `export_sha256` mapping. Verify the reference points to that export.
- `training_prompt_sha256` records the reviewed training prompt template.
  Check the training and evaluation templates for intended differences.
- `selection_split` must be `validation` and `selected_variant` must
  match the audited variant. For a test report also supply
  `e10_receipt_sha256` and verify the one-time test receipt independently.
- `evaluation_rights_reviewed`, `model_license_reviewed`,
  `f06_identity_verified` and `comparison_notes_reviewed` must be true
  only after the custodian has reviewed the corresponding evidence.
  Record missing GPT/authentic-only comparisons and their reasons in the
  audit receipt.

These assertions are not signed or independently authenticated by the helper.
Check model license and adapter sharing conditions, actual F06 identity,
selection chronology and custody before any release decision. A reported
checkpoint reload is not a new reload verification. The helper reconciles
stored aggregate scores; it cannot recompute corpus metrics from sentence
scores alone. Use an authorized local prediction audit for independent
recalculation where available. Hardware and nondeterministic kernels can
affect repeated runs.

## Verification

Run `python -m pytest tests/test_g02_reproducibility.py -q`. All tests use
self-authored simulated evidence. The `checks_passed` result means the
implemented checks passed on supplied evidence. It grants no release rights.
