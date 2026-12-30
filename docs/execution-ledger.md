# Execution ledger

Snapshot 2026-12-29 UTC. Coordinator reviewed the canonical WP definitions and current receipts. Dependencies are acceptance gates, with optional or conditional inputs noted. See [coordinator guide](project-plan/work-packages/00-COORDINATOR.md). No private corpus text or IDs are included.

## Integration evidence

Squash merges #11 (B04), #12 (B07), #10 (E01), #13 (F05) were verified on master. Their exact-head CPU checks succeeded. E01 remains provisional and B07 remains source-only. Master after #19 was `d7f419688072f577195afc676f6dce0b35347fde`. PR #14 and #7 had successful exact-head CPU checks, but real benchmark and extraction quality gates remain unmet. No training or evaluation rights are inferred from internal research access.

## Dependency and status register

| WP | Dependencies | State and next action |
|---|---|---|
| A01 | — | Integrated foundation; receipt PARTIAL |
| A02 | — | Integrated contracts; receipt PARTIAL |
| A03 | — | PASS #18 squash; transfer review integrated |
| B01 | — | PASS engineering; training/evaluation rights unverified |
| B02 | A02, B01 rights for live | Engineering PASS; linguistic verification pending |
| B03 | A02 | PARTIAL; scan/rights pending |
| B04 | A02 | PASS fixture infrastructure; #11 squash; head `3b20671253bb9b7d12c030c27b1b408c8ee304c6` |
| B05 | A02, B04, approved B02/B03, B07 | PARTIAL #43; 15 owner decisions imported locally, 12 provisional pairs, 3 ambiguous bracket exclusions; no independent validation |
| B06 | A02, B07 and B02 or permitted B03 | PARTIAL #24; fixture extractor passes CI; rights and linguistic review pending |
| B07 | A02, B02/B03 inventory | PARTIAL source freeze; #12 squash; 11 quarantined; head `0b04ff5f7a45542062b541514338bf33ad102bd9` |
| B08 | A02, B05 real pairs, B07 | Blocked on reviewed pairs and rights |
| C01 | — | PARTIAL #7/#25; fresh 50-entry assistant visual review failed 95% field gate; full extraction blocked |
| C02 | A02, C01 rights | Blocked on C01 approval |
| C03 | C02 | Blocked on C02; optional |
| C04 | A02 | PASS #21 squash; 218 self-authored concepts |
| C05 | A02, C04 | PARTIAL #30; 13 low-confidence candidates, 205 unknown; source rights review |
| C06 | B03 approved or B06 train-safe | Waiting on dependencies or implementation |
| C07 | C04, C05; C06/B06 preferred | Waiting on dependencies or implementation |
| C08 | C07, upstream evidence | Waiting on dependencies or implementation |
| D01 | A02, A03 | PASS fixture framework #29 squash |
| D02 | A02, B08 train | Waiting on dependencies or implementation |
| D03 | D01, D02, B06, D06 | Waiting on dependencies or implementation |
| D04 | D01, D02, C08, D06 | Waiting on dependencies or implementation |
| D05 | D01, B08 train, C08 | Waiting on dependencies or implementation |
| D06 | A02; B07 interface when available | PASS fixture infrastructure #23 squash |
| D07 | B08, D06, available D03–D05 | Waiting on dependencies or implementation |
| E01 | — | PARTIAL provisional #10/#27 squash; expanded evaluation 22/30, full gate failed |
| E02 | A02 | PASS fixture infrastructure #19 squash |
| E03 | B08, E02 | PARTIAL #14; frozen-reader fixture CI passes; real B08 and evaluation rights pending |
| E04 | E03, E02, approved provider and rights | Waiting on dependencies or implementation |
| E05 | E01, E03, E02 | PARTIAL #32; frozen validation wrapper fixture CI passes; real benchmark and E01 gate pending |
| E06 | A02, E01 provisional | PASS infrastructure #20 squash; GPU-tested runner |
| E07 | E06, E01, free GPU | PASS synthetic T4 smoke evidence #26 squash; full training gated |
| E08 | B08, E03, E06, E07, permitted GPU | Waiting on dependencies or implementation |
| E09 | D07, B08, E03, E06, E07, permitted GPU | Waiting on dependencies or implementation |
| E10 | E03, E05, E09 | Waiting on dependencies or implementation |
| F01 | A02 | PASS #8 squash; exact-head CPU success |
| F02 | A02 | PASS #28 squash; 5000-character bound aligned with F01 |
| F03 | E01, F02 | PASS infrastructure #34 squash; actual NF4 smoke blocked by GPU runtime |
| F04 | A02 | PASS #33 squash; browser fixture and 390 px scrolling verified |
| F05 | — | PASS local feasibility #13 squash; head `5585c46bb5a50e06cead25bb07ccdb6af19cef44` |
| F06 | E10, F03, F05 | Waiting on dependencies or implementation |
| F07 | F01, F02, F04, F05, F06, E10 | Waiting on dependencies or implementation |
| G01 | B08, D07, source receipts | PARTIAL #37; audit tooling CI passes; actual B08/D07 release and rights audit pending |
| G02 | E10, E03, training manifests | Waiting on dependencies or implementation |
| G03 | A01; finish after E10/F07 | PARTIAL #35; evidence-backed draft; final results await E10/F07 |
| G04 | F07, G01, G02, G03 | Waiting on dependencies or implementation |

## Current queue

Resolve authentic-pair review and rights, C01 failed field gate, and E01 proficiency gate. G01/G03 await real release and evaluation evidence. B08, E03, E05 real benchmark and training remain gated on reviewed pairs and action-specific rights. C01/C02 require fresh independent 95% field validation. No paid compute or public release is authorized.

## Recent integration events

- #8 F01 was already merged at `6bcba048684cd6eae457f1937952b88b2bb038d7`; head `76513d006b3d2bbc3f26d2a5a7bf1b4c2114d6a9` had successful CPU CI.
- #20 E06 squash `abb644bb99e90db459d82b1262ac9c0f2fe249bc`, #23 D06 squash `8ed4f49d82dadde4c0b7e69a4c3613110d902a15`, #26 E07 squash `b44598831e7cd09c1bf81c1bc5e0ea45a96b11fb`, and #29 D01 squash `7b7cd12b06a6a81b5b74d710a8afb3ca9e8a1bbc` were verified on master after exact-head CPU success.
- #16 overlaps E06/E07 and E05. E06 and E07 are now integrated; E05 real benchmark remains gated. #17 B05 remains partial pending rights and independent linguistic review.
- #24 B06 and #25 C01 have successful CPU checks and useful infrastructure. Real lexicon rights/review and fresh visual validation remain unmet.
- #27 E01 squash `498fab2ff32800779f81634444e5b63a82a27f3d`: exact-head CPU passed; 30-case benchmark remains provisional.
- #28 F02 squash `1563daf1a4c39b52a7efe2e4626972d528b6e888`: exact-head CPU passed after input-bound alignment.

- #34 F03 squash `066a789ac2c9e1ce199561c905eb6ba53554cc44`: exact-head CPU success; fixture provider verified, real NF4 smoke unrun.
- #33 F04 squash `00bab1d40d73bdba360b15827eb7a6496f0c679f`: exact-head CPU success and browser rendering verified at desktop and 390 × 844.
- #14 E03 head `7db4edd1c8423980a9b0d2b6f9f65aecbb39a625` and #32 E05 head `31adf39c319f4c970425843b80919a2d5663df17` passed CPU CI; real benchmark remains blocked.
- #35 G03 is an incremental draft; final claims await E10/F07.

## Latest gate review

- Master after #36: `6e643d3220348e51c51f921b3da1a0d1c8625a54`; [push CI](https://github.com/leweex95/CsangoLLM/actions/runs/52640511105) passed.
- #25 fresh C01 assistant visual audit: headword 94%/94%, year 100%/57.9%, attestations 78.9%/78.9%, origin 91.3%/63.6%, donor 100%/62.5%, senses 97.4%/97.4%, semantics N/A/0%, references 51.4%/41.9% precision/recall. No independent human certification. Gate remains failed.
- #14 [exact-head CI](https://github.com/leweex95/CsangoLLM/actions/runs/52640041423) passed at `7db4edd1c8423980a9b0d2b6f9f65aecbb39a625`.
- #32 [exact-head CI](https://github.com/leweex95/CsangoLLM/actions/runs/52641048865) passed at `28bff6ea6988477570feebfb4271f8abc10ff3d7`.
- #37 [exact-head CI](https://github.com/leweex95/CsangoLLM/actions/runs/52640949337) passed at `284911145b0e4bc8bd57b7eb87acc2e940fcd024`. Actual release audit remains blocked.
- B03 additional 1907 archive lead is accessible at the landing page. Full-item automated harvesting is restricted and item-specific reuse rights remain unknown. No source was extracted or transferred.

## Owner-reported MoMa permission

The owner reports receiving written permission to use the MoMa corpus. Record the
source-specific evidence reference, date and authorized actions in private steward
storage before changing the rights registry. The report supports preparing the
internal train/evaluation workflow. External processing and redistribution require
explicit evidence for those actions. The comparison to ÚESz does not establish
ÚESz permissions. No corpus text or permission document is included here.

B05 remains subject to linguistic review. The private pilot's drafts.jsonl contains
machine-screened proposals, and validation/test remain isolated. The owner can review
locally with a qualified Northern Csángó reviewer.

## Personal research scope and review

The owner reports written MoMa permission for sole personal noncommercial
research on 2026-12-30. This includes local research training and evaluation
within that scope. Keep original permission evidence private. Third-party
processing and public release remain unconfirmed. Commercial publication is
excluded. Reconcile source registry evidence before generating releases.

The owner supplied 15 B05 decisions, four accepted and eleven rejected with
corrections. The pilot hash and four accepted-text anchors were checked locally.
A new private mapping retains the decisions and marks independent validation
false. Ten of 25 screened drafts remain unreviewed. No private text or IDs are
included here. #41 adds conservative editorial-bracket handling. B05 integration
and independent validation remain open.

## Local B05 execution

The owner-attested personal noncommercial MoMa rights record passed the A02
source-registry schema. Third-party processing remains unconfirmed and public
release is blocked. #43's checksum-bound importer processed 15 owner decisions.
The provisional assembler produced 12 pairs and excluded three ambiguous
bracket cases. No pair is independently validated or release approved. Files
remain in private local storage. No corpus text was transferred.

#42's guarded prompt boundary and #45's synthetic dry run passed fixture CI.
The installed textgenhub browser implementation can log prompts and close other
tabs; live use remains disabled. #46 train/evaluation bracket guards were squash-merged at `184ac8f08265e49446ad789e84797918a8291278`; exact-head and [master push CI](https://github.com/leweex95/CsangoLLM/actions/runs/52707508933) passed. The separate E03 reader still needs its own guard.
Mistral CPU comparison is being prepared using public self-authored prompts.
