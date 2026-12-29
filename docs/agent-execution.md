# Agent execution and cost policy

## Operating model
Use one coordinator and at most three active implementation chats. The coordinator maintains the ready queue; implementation chats execute only assigned WPs. Start the next ready task as soon as its explicit dependencies are accepted. Reuse a chat for a compatible next WP to avoid repeated master context. The 46 WPs are not 46 simultaneous agents.

## Context budget
1. At the start of a fresh chat, provide its standalone WP prompt. In a persistent worker chat, provide MASTER.md once, then only the next WP assignment.
2. Read the root AGENTS.md, the assigned WP, its prerequisite receipt(s), and the smallest set of relevant source files. Do not load the consolidated prompt pack or whole repository unless a concrete dependency requires it.
3. Search by named module/path and inspect focused diffs. Reuse evidence when its commit, inputs and environment still match.
4. Return only the required concise WP handoff. Do not reproduce the roadmap or full source contents in the response.

## Spend and execution limits
- No paid inference, paid GPU, subscription/API setup, or nontrivial external data transfer without owner approval. Before an authorized operation, state request/row/token estimate and budget cap; stop at cap.
- Use bounded batches, caching, resumable checkpoints and deterministic seeds. No repeated broad research or uncapped collection/generation.
- Two retries per operation; no more than three diagnostic cycles for one unresolved failure. A retry requires new evidence. Then stop and report the blocker.
- Timebox each WP. When criteria are met, stop. Optional etymology and other non-critical work must not block the critical path.
- Keep free GPU work serial when resources are shared. Do not run competing model downloads or training jobs.
- Prefer focused tests; run broad verification only for shared contract/integration changes or required CI. Never rerun unchanged expensive checks without a reason.

## Status transitions
Use `NOT_STARTED`, `READY`, `IN_PROGRESS`, `BLOCKED`, `PARTIAL`, `DONE`, or `SKIPPED` in the coordinator's private working notes. A WP's final handoff uses the required `PASS | PARTIAL | BLOCKED | SKIPPED` vocabulary. Update status only when evidence supports the transition; include owner/chat and next dependency. Do not treat status text as a substitute for artifact review.

## Lightweight cost record
For external calls, GPU use or bulk generation, capture operation, count, actual time/cost, cache/batch settings and result in the WP receipt. For CPU-only local work, report elapsed time only when material. If provider billing is not observable, say so instead of claiming zero cost.
