# Aggregate monitoring

The G02 monitor projects one E03 benchmark run into a compact JSON report.
It does not run inference, open dataset splits, publish data, or establish
linguistic quality. Only the aggregate projection should be considered for
presentation, after the custodian approves disclosure. Keep original benchmark
reports and real outputs in authorized private storage.

## Local use

```sh
python -m csango_llm.monitoring BENCHMARK.json REPORT.json \
  --model base --run-id run-001 --kind fixture --at 2026-12-29T12:00:00Z
```

Add `--previous REPORT-001.json` for a later run of the same model,
configuration, benchmark manifest, split, sample count and run kind. The
output must not already exist. Specify `--kind real` only for an authorized
real run with verified provenance. The timestamp is the caller's UTC time.
The module accepts E03 benchmark JSON and exports no records, prompts,
references, predictions or model configuration. Identifiers must be opaque,
non-sensitive labels supplied by the operator.

## Interpretation

The report includes the benchmark and configuration hashes, count, failures,
mean latency, corpus metrics, optional changes from the previous comparable
report and warnings. Changes are current minus previous. Lower TER is
better. Warning thresholds are a drop of 2 chrF++ points, an increase of
5 TER points, or a drop of 0.05 in exact match or lexical F1. These are
also issued for a 5 percentage point increase in failure rate or a mean
latency increase of at least the greater of 100 ms and 25% of prior latency.
These are operational alerts, not acceptance thresholds or significance tests.
Investigate alerts with the authorized evaluator. Never tune on the final
test set. This helper rejects test reports. Compare new versions on validation;
a separately authorized monitoring cohort needs its own integration. A changed
model configuration or dataset requires a new series. No automatic retraining,
publication or deployment is enabled.

## Status

Synthetic unit tests cover projection, regressions and mismatched cohorts.
Real continuous monitoring and model quality remain contingent on an
authorized benchmark, actual model runs and owner-approved custody. The
report does not prove input rights, independent review or publication safety.
