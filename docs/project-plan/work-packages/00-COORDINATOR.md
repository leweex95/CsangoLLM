# CsángóLLM — Luna implementation prompt pack

**Version:** 1.0 | **Planning date:** 2026-12-29 | **Hard deadline:** 2027-01-15
**Project:** Public repository `leweex95/CsangoLLM`
**Use:** Copy the MASTER PROMPT and one WP prompt into a separate Luna chat. Supply the actual repository URL/branch and artifact locations if not already visible. Execute only the assigned WP. Start a new independent chat when another WP becomes ready.

## 0. Coordinator launch plan (not an implementation assignment)

The 47 WPs are acceptance units, not a requirement for 46 PRs or simultaneous chats. Use one coordinator plus at most three active implementation chats. Keep compatible sequential WPs in the same chat after acceptance; reassign workers from a rolling ready queue. This cap limits duplicated context, review load and accidental parallel spend. Never make a chat wait for an optional dependency. Group sequential small WPs in one chat only after its current deliverable is accepted, without changing their individual acceptance gates.

| Wave | Ready work | Trigger |
|---|---|---|
| 0 | A01, A02, A03, B01, C01, E01, F05 | Start immediately; A01/A02 coordinate file boundaries; A03 reviews Vuyko method |
| 1 | B03, B04, B07, C04, D01, D06, E02, F01, F02, F04, E06 | A02 contracts available; E06 additionally requires E01 provisional model |
| 2 | B02, C02, C05, E07, F03 | Corresponding access, concept, runtime or API prerequisite available |
| 3 | B05, B06, C03, C06, C07, C08, B08 | Consume approved incremental source batches; group partition before publication |
| 4 | D02–D05, E03–E05, E08 | Frozen authentic train/validation/test release; appropriate vocabulary stream ready |
| 5 | D07, E09, E10, F06 | Synthetic release, training and comparison dependencies satisfied |
| 6 | F07, G01–G04 | Real artifacts; G01/G03 start earlier incrementally |

These waves are illustrative, not barriers. Do not launch every listed WP at once; start only the first three independent implementation tasks plus the coordinator. Keep C01/C02 optional. A03 must finish before D01's generation design is accepted; other method-specific tasks may continue on fixtures and consume A03's transfer note when ready. The individual prompt's explicit dependencies are authoritative. Coordinator prioritizes B01 → B02/B03 → B05/B07 → B08 → D07 → E09 → E10 → F06/F07 → G04. Parallelize C04/C05, D01/D06, E02/E06 and F01/F02/F04/F05 from the outset. No GPU contention: E08/E09 may share infrastructure but run serially if only one free GPU is available.

### Deadline gates (Budapest local dates)

- Dec 30: If permitted MoMa collection is unavailable, activate the historical-source fallback; keep a minimal connector/permission request but stop reverse-engineering.
- Jan 3: If legitimate ÚESz access is unavailable, conclude C01/C02 blocked; skip C03; no hand-built etymology database.
- Jan 4: Freeze a first authentic dataset or declare data insufficiency. Targets 500–2,000 pairs and ≥100 independent authentic test pairs; these are feasibility targets, not proof of quality. Smaller data can support a limited experiment, never a credible native-level claim.
- Jan 7: Freeze synthetic training release (target 5,000–15,000 accepted examples, not mandatory if quality, rights, compute or quota prohibit). No new features after this date.
- Jan 10: Finish or stop training. If resources are scarce, prioritize mixed-data variant and base comparison; authentic-only is desirable but droppable. Never label an unexecuted notebook as a trained model.
- Jan 12: Real hosted inference or explicit local runnable web fallback. A static demo with canned translations is not a live hosted translator.
- Jan 13–15: Fix defects, finalize reproducible evidence, tag or prepare final release. No deadline extension.

## Coordinator acceptance template (use for each returned WP)

- WP ID / status / owner chat / branch / PR or commit:
- Required dependencies and artifact versions actually consumed:
- Produced artifacts and checksums, real vs fixture:
- Rights and data sensitivity/status:
- Exact validation command(s), pass/fail, measured statistics:
- Acceptance criteria met vs unmet, actual time/cost:
- Blocker/decision (if any), next now-ready WPs:
- Merge/approval state:

## Scope corrections relative to original roadmap

1. B07 is implemented early and applied before B05/B06 release; no corpus-derived dictionary, template or synthetic generator gets held-out source records. Validation selects models; sealed final test is evaluated once by E10. This is necessary for credible improvement claims.
2. C01–C03 are optional and cannot delay C04–C08/D04/D05. B03 historical data research starts while MoMa investigation runs.
3. D03/D04/D05 are independent generation streams, with D06 prepared in parallel. D07 may drop a blocked stream rather than delay training. Volumes are conditional on quality, rights and compute.
4. E04 GPT baseline requires authorized API/tool access and data-processing rights; no costs assumed. E08 authentic-only variant may be skipped if free GPU quota is scarce. E09 is still critical for a genuine fine-tuning showcase.
5. F05 begins on day one. A static portfolio page is not a live LLM demo; local real-model web UI is the explicit lower-scope fallback. A fully live public site remains the target.
6. All time estimates are planning timeboxes, not proven delivery estimates. Parallel code implementation can move ahead on fixtures, but empirical work can only finish on eligible real inputs and usable hardware. No guarantees regarding MoMa/ÚESz permissions, free GPUs, model performance or hosting availability.
