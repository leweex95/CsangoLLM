# CsángóLLM — Luna coordinator guide

**Version:** 1.1 | **Plan date:** Dec 29, 2026 | **Hard deadline:** Jan 15, 2027  
**Repo:** https://github.com/leweex95/CsangoLLM

## Mandatory PR reconciliation

Before each new scheduling cycle, inventory every open PR. Inspect its actual diff, owner and scope, dependencies, current master implementation, mergeability, reviews and mandatory exact-head CI. Record one disposition per PR in the execution ledger. Resolve upstream stacks in order. Preserve valuable changes before closing superseded PRs, and synchronize or repair failing candidates before merging. Merge independently useful verified partial infrastructure only within the standing owner authorization, keeping full WP acceptance separate. Verify master and push CI after integration. Avoid duplicate PRs and dispatch no new work until reconciliation is complete.

## Standing autonomous merge authorization

The owner authorizes squash-merging PRs for existing work packages without
additional merge confirmation when all mandatory exact-head CI checks pass,
dependencies are satisfied, changes stay within assigned scope, no private or
restricted data is exposed, and quality gates are preserved. Full acceptance
must be satisfied unless the coordinator instructions explicitly permit
partial acceptance. Record partial infrastructure separately from WP completion.

Reconcile PRs before scheduling, resolve stacks in dependency order, preserve
valuable changes before closing superseded PRs, and verify master and push CI
after each merge. Update the execution ledger with evidence and proceed to the
next eligible work. Escalate genuine permission restrictions, material scope
changes, spending, licensing decisions and public releases. Do not bypass
branch protection or runtime security controls. This authorization does not
permit publishing models or data, spending, or transferring private data.

## Evaluation-first execution priority

The owner prioritizes an end-to-end evaluation and LLMOps demonstration. Schedule E03, E06, E10, F06/F07 and G02/G04 infrastructure as soon as their actual prerequisites permit. Add repeatable monitoring of recorded runs, regressions, latency and failures to G02. Use synthetic fixtures for engineering verification where useful and label them clearly. Real benchmark and deployment acceptance still require the specified rights-cleared artifacts, trained models and held-out gates. Do not rerun or tune on sealed test data for monitoring.

## Research scope and proportionate review

The immediate goal is a private research PoC with an evaluation and LLMOps
presentation. Owner-reviewed V1 labels can support a clearly marked exploratory
experiment. Independent linguistic validation is not a prerequisite for that
experiment. Record whether labels were individually reviewed or bulk-marked,
and describe model-generated Hungarian as such. A versioned dataset is a
snapshot, not a certification of translation accuracy.

Keep the existing formal B08 acceptance criteria and benchmark claims separate.
For exploratory runs, use the existing private provisional research route where
its provenance and source checks can be satisfied. Do not require a separate
linguist or per-entry evidence document when the owner has actually reviewed
the text. Where only bulk status is available, mark labels as weakly supervised
and report that limitation. Do not invent missing provenance or claim that a
newer dataset is the frozen benchmark. Preserve the frozen partitions,
quarantine, source permissions and removal of editorial text from model inputs.
Use validation for development and reserve the sealed test for final evaluation.
Private MoMa content stays local under the reported personal research permission.

## Launch and sequencing
These 54 WPs are acceptance units, not 46 PRs or simultaneous chats. Run one coordinator and at most 3 implementation chats. Start only independent, ready tasks; roll workers to the next ready WP after acceptance. Never leave a chat waiting on optional inputs. Compatible sequential WPs may share a chat, but retain each WP's acceptance gate. A01/A02 coordinate file boundaries; the WP's stated dependencies take precedence.

| Wave | Ready WPs | Gate |
|---|---|---|
| 0 | A01, A02, A03, B01, C01, E01, F05 | Start; A01/A02 agree paths; A03 reviews Vuyko method |
| 1 | B03, B04, B07, C04, D01, D06, E02, F01, F02, F04, E06 | A02 contracts; E06 also needs E01 provisional model |
| 2 | B02, C02, C05, E07, F03 | Matching access, concepts, runtime or API ready |
| 3 | B05, B06, C03, C06, C07, C08, B08 | Approved incremental sources; partition before release |
| 4 | D02–D05, E03–E05, E08 | Frozen authentic splits; relevant vocab stream ready |
| 5 | D07, E09, E10, F06 | Synthetic release and training/comparison dependencies |
| 6 | F07, G01–G04 | Real artifacts; G01/G03 may start earlier incrementally |

Waves are guidance, not barriers; launch no more than 3 workers at once. C01/C02 are optional. A03 must inform D01's accepted generation design; other method-specific work may use fixtures meanwhile. Priority path: B01 → B02/B03 → B05/B07 → B08 → D07 → E09 → E10 → F06/F07 → G04. Parallelize C04/C05, D01/D06, E02/E06 and F01/F02/F04/F05 early. C01/C02 must not block C04–C08/D04/D05. E08/E09 may share infra, but serialize on a single free GPU.

## Continuous improvement queue

Schedule H01 → H02 → H03 → H04 → H05 → H06 → H07 as their inputs become
available. Infrastructure may use synthetic fixtures without claiming a real
GPU run. H01 can consume the private V1 research import independently of formal
B08 acceptance. Keep existing frozen assignments and test quarantine intact.
H03 uses a trusted private execution boundary and bounded free GPU capacity.
H04 selects on the same paired validation cohort and keeps the champion on
inconclusive results. H05 verifies health and rolls back on failure. H06 renders
approved aggregate release evidence. H07 verifies the complete local loop.
Existing WPs remain tracked separately. Reconcile open PRs before scheduling.

## Deadline gates (Budapest local dates)
- **Dec 30:** If permitted MoMa collection is unavailable, switch to historical-source fallback; keep only a minimal connector/permission request and stop reverse-engineering.
- **Jan 3:** If legitimate ÚESz access is unavailable, mark C01/C02 blocked, skip C03; no hand-built etymology database.
- **Jan 4:** Freeze first authentic dataset or declare insufficient data. Feasibility targets: 500–2,000 pairs and ≥100 independent authentic test pairs. Smaller sets permit limited experiments, not credible native-level claims.
- **Jan 7:** Freeze synthetic train release (target 5,000–15,000 accepted examples, conditional on quality, rights, compute and quota). No new features after.
- **Jan 10:** Finish/stop training. If resources are scarce, prioritize mixed-data variant + base comparison; authentic-only is droppable. An unrun notebook is not a trained model.
- **Jan 12:** Real hosted inference or explicit local runnable web fallback. Canned/static translations are not a live translator.
- **Jan 13–15:** Fix defects, finalize reproducible evidence, tag or prepare release. No extension.

## WP return checklist
For every WP record: ID/status/owner chat/branch/PR or commit; consumed dependencies and versions; artifacts/checksums and real-vs-fixture; rights/sensitivity; exact checks/results and actual time/cost; met/unmet acceptance; blockers/decisions; newly ready WPs; merge/approval state.

## Scope decisions
1. Apply B07 split isolation before B05/B06 release; no held-out records in derived lexicons, templates or synthetic generation. Validation selects; E10 opens final test once.
2. C01–C03 are optional; no delay to C04–C08/D04/D05. Run B03 historical-source research alongside MoMa investigation.
3. D03/D04/D05 are independent streams; prepare D06 in parallel. D07 may omit blocked streams rather than delay training. Volume depends on quality, rights and compute.
4. E04 GPT baseline requires authorized API/tool access and data-processing rights; no assumed spend. E08 may be skipped if free GPU quota is scarce; E09 remains the main fine-tuning showcase.
5. Start F05 on day one. Target public live demo; local real-model web UI is fallback. Static portfolio page is not live inference.
6. Timeboxes are estimates, not delivery guarantees. Fixtures unblock code, not empirical claims. MoMa/ÚESz permissions, free GPUs, model performance and hosting are unverified.
