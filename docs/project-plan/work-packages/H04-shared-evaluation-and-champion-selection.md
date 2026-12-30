# H04 — shared evaluation and champion selection

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns src/csango_llm/selection/ and tests/test_h04_*.

## Dependencies
H01, H03, E02, E03, E10.

## Tasks
Evaluate champion and challengers on the same versioned paired validation set, decoding settings and metric definitions. Compare paired outcomes, latency, failures and relevant slices. Use predeclared minimum gain and uncertainty checks. Keep champion when evidence is insufficient. Reserve sealed test for final predeclared evaluation.

## Acceptance
Deterministic fixtures cover winning, tied, failing and incomparable candidates. Produce a machine-readable promotion decision and stakeholder-readable rationale. Record proxy labels separately from paired references.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
