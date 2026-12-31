# Data card — research status

## Scope and provenance

The target is Northern Csángó, with Szabófalva, Kelgyest and Jugán as core source leads. Village labels alone do not prove dialect identity. Other settlements remain separate pending review. [B01](work-packages/B01.md), [B02](work-packages/B02.md) and [B03](work-packages/B03.md) document access and historical limitations. Training, evaluation, redistribution and external processing rights require separate evidence.

## Frozen source inventory

[B07](work-packages/B07.md) reports 767 cleaned source records allocated 608/50/109 to train/validation/test across four connected groups. These are source candidates, not verified translation pairs. The quarantine excludes eleven endpoints of unresolved cross-split similarities. [B04](work-packages/B04.md) records the subsequent eligibility counts. Group imbalance limits subgroup evaluation.

The current integrated receipts do not establish an approved authentic paired release or a native-validated lexicon. Keep validation/test out of retrieval, generation and tuning. Synthetic outputs retain parent lineage and remain synthetic even when words are attested.

## Modern terms and limitations

[C04](work-packages/C04.md) provides 218 Hungarian concepts in eight domains. These are source concepts with unknown target attestation. Proposed Romanian-derived or other forms require independent linguistic review. [D06](work-packages/D06.md) provides conservative screening and an independent collision-check interface. No automatic score establishes speaker acceptance.

No corpus text, speaker identifiers or private assignment files are included here. Release requires rights clearance, review and immutable manifests.

## Current integration status

The owner reports personal noncommercial MoMa research permission. Private
research release v1.1.0 contains 271 training, 42 validation and 97 sealed test
pairs. Model-proposed Hungarian inputs were bulk accepted as weak labels.
Validation contains one connected group. The frozen source inventory contains
50 validation assignments in that same group. Additional independent groups
are needed for the current promotion policy. No test payload was opened in the
latest recheck. The formal B08, E10 and F07 acceptance criteria remain open.

## Diagnostic evidence and release limits

The [G02 audit](audits/g02-kaggle-diagnostics.md) verifies the saved
training and validation upload order and recorded hashes against the private
v1.1.0 snapshot. The 42 validation pairs share one connected group, so
[H04](evaluation/champion-validation-evidence.md) could not estimate grouped
uncertainty. The saved labels remain weak and do not establish linguistic
accuracy. The matched 4B base comparison is unavailable. No sealed test payload
was opened for the audit.

The personal noncommercial research permission does not establish public
redistribution or external processing rights. Additional independently grouped
references need action-specific permission and overlap review. E10 and F07
acceptance remain pending, as does any champion release.
