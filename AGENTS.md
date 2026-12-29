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
Each WP reports status, branch/commit/PR if real, artifacts, prerequisites used, checks and results, blockers, and next ready WPs. Never claim a fixture run as real acquisition, training or deployment. Do not merge or publish model/data releases without owner authorization.
