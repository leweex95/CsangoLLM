# G01 data audit

**BLOCK for training, evaluation and distribution.** This is an incremental
review of public receipts. B08 and D07 release files were unavailable for
independent verification. The [aggregate snapshot](data_audit.json) records
the evidence and limitations.

## Evidence

The [B01](../work-packages/B01.md) and [MoMa source review](../sources/moma.md)
record owner permission for bounded internal research. Training, evaluation,
external processing and publication require separate decisions. Source HTML
may contain identifying information. Keep raw material and private IDs in
authorized storage. Consent, retention and redistribution need steward review.

[B02](../work-packages/B02.md) reports 18 interviews and a later cleaned
inventory. [B07](../work-packages/B07.md) reports 767 frozen candidates across
608 train, 50 validation and 109 test records. It reports zero cross-split
links at the 0.9 threshold. Eleven endpoints of seven review links were
quarantined. [B04](../work-packages/B04.md) reports 602, 48 and 106 eligible
records after exclusion, with zero quarantined descendants in its output.
These counts concern candidates and processing eligibility. They do not
establish translation quality or release rights. One connected group supplies
all training and one supplies validation; speaker identity across interviews
remains unverified. Kelgyest has no holdout.

[B03](../work-packages/B03.md) records provisional historical readings.
The [historical review](../sources/historical.md) distinguishes original
edition copyright from scan conditions and reuse rights. No historical
training or redistribution clearance is established.

## Local release verification

Run the audit only in the authorized steward environment. Keep the spec,
lineage index, quarantine and release files private. The spec contains
`registry` pointing to A02 source registry JSONL, `lineage` pointing to
metadata JSONL, `quarantine` and `quarantine_sha256` for the verified
private ID list, and `artifacts` entries with `kind` (authentic or synthetic),
`manifest` and `sha256`. Paths are relative to the spec directory.
Each release manifest follows A02 benchmark_manifest. Lineage rows contain
`id`, `kind`, `split`, `source_id`, `rights_ref`, `version` and
`parent_ids`. Raw roots use kind `raw`. Verify the original B07 quarantine
checksum before preparing the ID list.

    python -m csango_llm.data.audit <private-spec.json> --output <new-private-audit.json>

The command checks file hashes and counts, A02 schemas, action evidence and
dates, lineage, quarantine, group overlap and exact or near text overlap.
Near review uses B07's 0.8 review and 0.9 near thresholds with a 12-character
minimum. A comparison budget exhaustion blocks the audit. Output contains
aggregate counts and action decisions. Action status reflects recorded rights
only. The overall status also includes integrity and leakage checks.

The steward must independently verify source permission evidence, consent,
retention, derivative and weight rights, generator versions and domain balance.
Inspect tracked files and secrets before release. A path-only public tree
inspection found no model weight, audio, PDF, key or environment files.
It does not establish that tracked text contains no sensitive information.
If leakage is found after training, exclude affected data and assess retraining.

## Verification

Four fixture tests cover hashes, rights, cross-split lineage, quarantine and
exact overlap. Ruff passed on the audit script and tests. No private release
was opened and no GPU or paid API was used. Re-run against actual manifests
when B08 and D07 are available. G04 remains blocked for release.

## Current owner-reported scope

The owner reports written permission for personal noncommercial local MoMa research, including training and evaluation. External processing and public release remain unconfirmed. The artifact-level BLOCK above remains until actual release manifests and lineage are audited. No private evidence is included here.
