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
| B05 | A02, B04, approved B02/B03, B07 | PARTIAL local pilot; no approved release or PR; rights and bilingual review pending |
| B06 | A02, B07 and B02 or permitted B03 | PARTIAL local research; no approved lexicon or PR; rights and review pending |
| B07 | A02, B02/B03 inventory | PARTIAL source freeze; #12 squash; 11 quarantined; head `0b04ff5f7a45542062b541514338bf33ad102bd9` |
| B08 | A02, B05 real pairs, B07 | Blocked on reviewed pairs and rights |
| C01 | — | PARTIAL #7 open; 95% field gate failed; hold; head `0e16536ea23b98154daf8c8ce84686c430dd7116` |
| C02 | A02, C01 rights | Blocked on C01 approval |
| C03 | C02 | Blocked on C02; optional |
| C04 | A02 | PASS #21 squash; 218 self-authored concepts |
| C05 | A02, C04 | Waiting on dependencies or implementation |
| C06 | B03 approved or B06 train-safe | Waiting on dependencies or implementation |
| C07 | C04, C05; C06/B06 preferred | Waiting on dependencies or implementation |
| C08 | C07, upstream evidence | Waiting on dependencies or implementation |
| D01 | A02, A03 | Waiting on dependencies or implementation |
| D02 | A02, B08 train | Waiting on dependencies or implementation |
| D03 | D01, D02, B06, D06 | Waiting on dependencies or implementation |
| D04 | D01, D02, C08, D06 | Waiting on dependencies or implementation |
| D05 | D01, B08 train, C08 | Waiting on dependencies or implementation |
| D06 | A02; B07 interface when available | #23 fixture infrastructure; CI correction underway |
| D07 | B08, D06, available D03–D05 | Waiting on dependencies or implementation |
| E01 | — | PARTIAL provisional #10 squash; full smoke gate failed; head `03ba828dc1ed11b84c918aedb3c8141e74a22f85` |
| E02 | A02 | PASS fixture infrastructure #19 squash |
| E03 | B08, E02 | PARTIAL #14 open; fixture only; B08 pending and E02 interface reconciliation required; head `f00ef55badecc5e449e80452efa1e52cce3ee6c8` |
| E04 | E03, E02, approved provider and rights | Waiting on dependencies or implementation |
| E05 | E01, E03, E02 | Waiting on dependencies or implementation |
| E06 | A02, E01 provisional | Waiting on dependencies or implementation |
| E07 | E06, E01, free GPU | Waiting on dependencies or implementation |
| E08 | B08, E03, E06, E07, permitted GPU | Waiting on dependencies or implementation |
| E09 | D07, B08, E03, E06, E07, permitted GPU | Waiting on dependencies or implementation |
| E10 | E03, E05, E09 | Waiting on dependencies or implementation |
| F01 | A02 | Waiting on dependencies or implementation |
| F02 | A02 | Waiting on dependencies or implementation |
| F03 | E01, F02 | Waiting on dependencies or implementation |
| F04 | A02 | Waiting on dependencies or implementation |
| F05 | — | PASS local feasibility #13 squash; head `5585c46bb5a50e06cead25bb07ccdb6af19cef44` |
| F06 | E10, F03, F05 | Waiting on dependencies or implementation |
| F07 | F01, F02, F04, F05, F06, E10 | Waiting on dependencies or implementation |
| G01 | B08, D07, source receipts | Waiting on dependencies or implementation |
| G02 | E10, E03, training manifests | Waiting on dependencies or implementation |
| G03 | A01; finish after E10/F07 | Waiting on dependencies or implementation |
| G04 | F07, G01, G02, G03 | Waiting on dependencies or implementation |

## Next queue

Continue C05, D01, E06, F01, F02 and F04 as capacity permits, with at most three active implementation chats and non-overlapping ownership. E06 is infrastructure only. E05 is the open-weight benchmark in the canonical definitions and waits on E03/E02. B05/B06 require action-specific rights and linguistic review before release. C01 remains gated at 95%; C04–C08 do not depend on it. Track actual runtime and cost in each receipt. No paid compute or public release is authorized.

## Integration events

- #15 squash `89b8ed1173f07ada25b2195c7a572a572b5f3bc8`: authorization and ledger integrated after exact-head CPU success.
- #18 A03 squash `5b36cac3cdc53fe3e5fc8a659190b605e9fd269f`: method review accepted; exact-head CPU success. D01 now eligible.
- #19 E02 fixture runner and metrics under review; local 4 tests and Ruff pass. E03 remains gated on B08.
- #19 squash `d7f419688072f577195afc676f6dce0b35347fde`: exact-head CPU checks passed after a positional callback typing correction.
- #16 contains overlapping E06/E07/E05 work and measured synthetic GPU smoke evidence. Split integration is being prepared on #20; #16 remains unmerged.
- #17 B05 remains partial pending rights and independent linguistic review. #21 C04 subsequently passed after import ordering correction.


- #21 C04 squash `c316dfcafeee8be6425a84ffda3418cadde83d27`: exact-head CPU checks passed after import ordering correction. C05 is eligible.
- #23 D06 is under exact-head CI review. #20 E06 is being reconciled with the measured #16 implementation.
