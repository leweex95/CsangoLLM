# H03 — gpu training orchestration

Read [shared instructions](../MASTER.md) and the [coordinator guide](00-COORDINATOR.md). This assignment owns src/csango_llm/orchestration/ and tests/test_h03_*; workflow changes coordinated with coordinator.

## Dependencies
H01, H02, E06, E07; authorized GPU runtime.

## Tasks
Provide manual workflow_dispatch and a trusted local release/drift trigger. Run pinned QLoRA model configurations with bounded GPU concurrency, immutable inputs and separate run IDs. Keep private datasets and adapters in authorized storage. Use a trusted private execution boundary; never run untrusted PR code on a self-hosted GPU. Support dry-run and failure receipts.

## Acceptance
Synthetic CI validates trigger decisions and the model matrix. A real GPU run requires available authorized free compute and records actual hardware, time, checkpoint and costs. No paid fallback or private upload by default.

## Boundaries
Use synthetic fixtures in public CI. Keep corpus text, identifiers, credentials, weights and private reports in approved private storage. Preserve frozen partitions and quarantine. Do not spend or transfer data externally without authorization. Record measured runtime, checks and real-versus-fixture evidence in the execution ledger. Follow the standing PR reconciliation and merge rules.
