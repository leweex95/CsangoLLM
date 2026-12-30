# H01 — versioned paired dataset releases

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns src/csango_llm/data/releases/ and tests/test_h01_*.

## Dependencies
B07, private V1 research import (#85); owner-authorized labels.

## Tasks
Create immutable local dataset snapshots from the annotation export. Preserve frozen split/group assignments, quarantine and raw provenance. Support explicitly paired validation labels on existing validation IDs without moving records. Keep test payload sealed. Record label origin, review basis, content hashes and delta counts. Reject duplicate IDs, changed frozen assignments and unapproved source use.

## Acceptance
A private snapshot manifest and split artifacts reproduce from the same inputs; synthetic tests cover changed labels, duplicates, cross-split leakage, quarantine and missing permissions. Report paired validation availability honestly.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
