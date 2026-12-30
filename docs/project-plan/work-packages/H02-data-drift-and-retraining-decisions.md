# H02 — data drift and retraining decisions

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns src/csango_llm/drift/ and tests/test_h02_*.

## Dependencies
H01.

## Tasks
Compare consecutive immutable training snapshots using new/changed pair counts, length and village distributions and character n-grams. Record thresholds, minimum sample sizes and a deterministic decision receipt. Distinguish correction volume from distribution shift. Ignore held-out changes for training triggers.

## Acceptance
Synthetic tests show no-change, small-sample, significant shift and corrections. Emit a version-bound retrain/no-retrain decision with reasons and configurable thresholds. No training or data transfer in this task.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
