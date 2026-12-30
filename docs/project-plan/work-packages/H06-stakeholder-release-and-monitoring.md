# H06 — stakeholder release and monitoring

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns web/monitoring/ and tests/test_h06_*; coordinate shared frontend files.

## Dependencies
H02, H04, H05, G02, F04.

## Tasks
Generate a stakeholder-focused release page from approved aggregate receipts. Show decision, quality and latency deltas, data version, known limitations, health and rollback target. Extend the existing local dashboard with data drift, experiments and releases. Keep public output sanitized and publish only with explicit authorization.

## Acceptance
Fixture tests validate the page and reject private text, IDs and secrets. Show no-promotion decisions and stale telemetry. Verify local browser rendering and document release-page regeneration.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
