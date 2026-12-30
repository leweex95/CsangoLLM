# H05 — local deployment and rollback

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns src/csango_llm/deployment/ and tests/test_h05_*.

## Dependencies
H04, F03, F06.

## Tasks
Package the selected base revision, adapter hashes, tokenizer, runtime and evaluation receipt into an immutable local release. Update a champion pointer atomically, warm up and smoke-test the API. Restore the previous pointer on failure. Preserve manual recovery and restrict public deployment to separately authorized releases.

## Acceptance
Synthetic integration tests cover successful promotion, failure and rollback. Verify a real local adapter when available. Record deployed identity, health and rollback target without exposing model files.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
