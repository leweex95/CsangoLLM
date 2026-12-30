# H07 — continuous improvement acceptance

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns tests/test_h07_* and docs/continuous-improvement.md.

## Dependencies
H01–H06.

## Tasks
Run an end-to-end local scenario from a new versioned snapshot through drift decision, training matrix, shared validation, selection, deployment and release page. Exercise no-gain and rollback paths. Record actual GPU evidence when available and label fixture-only results. Verify test remains isolated and private artifacts stay private.

## Acceptance
A reproducible fixture run passes in CI; a real run is reported separately with measured runtime and resources. Document operator commands, limitations and the next eligible action. No public model release without owner authorization.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
