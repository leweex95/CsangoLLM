# Local monitoring history

`csango_llm.monitoring_history` adds a G02 aggregate receipt from an E03
validation report to a new local history file. It does not run inference,
read datasets, publish results or schedule jobs. Use only authorized local
reports. Keep inputs and real outputs in approved private storage.

```sh
python -m csango_llm.monitoring_history BENCHMARK.json history-001.json \
  --model base --run-id run-001 --kind fixture --at 2026-12-29T12:00:00Z
python -m csango_llm.monitoring_history NEXT.json history-002.json \
  --history history-001.json --model base --run-id run-002 \
  --kind fixture --at 2026-12-29T13:00:00Z
```

The output is a JSON array compatible with the monitor's `runs.json` format.
It must be a new file. Prior history is never modified. Preserve successive
files in approved storage if immutable revisions are required. The same run ID
and identical projected content are an idempotent retry; conflicting content
fails. A comparable run must have a later timestamp. Different model IDs,
configurations, manifests, dataset versions, sample counts, metric sets or
run kinds cannot be compared. Keep fixture and real histories separate.
Final-test reports are rejected by the G02 projection.

The operator must verify provenance and rights, supply opaque non-sensitive
IDs and a truthful UTC timestamp, and explicitly select `real` only for an
authorized real run. Aggregation alone does not establish disclosure rights.
The local dashboard can consume an approved history as `runs.json`. Real
publication, automated scheduling and deployment require separate review.
