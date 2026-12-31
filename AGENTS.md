# Repository agent instructions

## Project and scope
CsángóLLM is a time-boxed proof of concept for standard Hungarian → Northern Csángó translation. The repository is public. Read [the project plan guide](docs/project-plan/README.md) and the assigned WP before implementation; do not infer scope from the full prompt pack.

## Cost and agent use
- One coordinator and at most three active implementation chats. Use a rolling ready queue and reuse a worker chat for compatible sequential WPs.
- No nested subagents, extra agents, paid APIs, paid compute, or unapproved data transfer unless the owner authorizes it.
- Read only the assigned task, its prerequisites, relevant files and owning instructions. Search narrowly; do not dump or reread the whole repository.
- Keep work inside the assigned WP and owned paths. No speculative tools, dependencies, dashboards or orchestration.
- Stop after the WP acceptance criteria or timebox. At most two retries per operation and three diagnostic cycles per unresolved failure; retry only with new evidence.
- Run targeted checks for changed behavior. Broader suites are for shared contract/integration changes or required CI.
- Record actual runtime, API/GPU use and costs. Do not report estimates as measured results.

## Data handling
Do not commit restricted corpus text, speaker-identifying data, secrets, model weights or unapproved generated outputs. Public visibility does not grant training or redistribution rights. Keep provenance and attested/proposed/synthetic distinctions explicit. See [MASTER.md](docs/project-plan/MASTER.md).

## Delivery

The owner authorizes autonomous squash-merging of existing work-package PRs when acceptance criteria are satisfied, or partial acceptance is explicitly permitted by the coordinator instructions. Verify all mandatory CI checks on the exact head, prerequisites, assigned scope, privacy and unchanged quality gates before merging. Always squash-merge PRs on the owner's behalf. Use `gh pr merge --squash` or explicitly select `squash` in the merge API, and use the expected head SHA where supported. Never use merge commits or rebase merge. If squash merge is unavailable, leave the PR unmerged and report the blocker. Respect branch protection and runtime security controls.

Verify master after each merge, update the execution ledger and continue eligible work. Escalate genuine permission restrictions, material scope changes, spending, licensing decisions and public releases. This authorization does not cover model/data releases, paid resources or private data transfers.

Each WP reports status, branch/commit/PR if real, artifacts, prerequisites used, checks and results, blockers, and next ready WPs. Never claim a fixture run as real acquisition, training or deployment. Do not merge or publish model/data releases without owner authorization.

## Layout and ownership

Python modules live in src/csango_llm/, tests in tests/ and the demo in web/. A02 owns contracts/ and schema fixtures. Coordinate shared dependencies, CI and root documentation with A01/A02 or the coordinator.

Group documents, speakers, sessions and duplicates before splitting. Keep held-out material out of training, retrieval and tuning. Keep generated corpora in ignored artifacts/.