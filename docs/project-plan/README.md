# Luna work package prompts

This folder is the execution plan for the CsángóLLM proof of concept, with a target release date of **January 15, 2027**.

## How to launch a WP in Luna

1. Open the matching file under [work-packages](work-packages/).
2. For a new chat, paste the **entire WP file**; it is self-contained. If keeping a persistent worker chat, paste [MASTER.md](MASTER.md) once, then paste only each next WP assignment.
3. Give Luna the repository URL: https://github.com/leweex95/CsangoLLM
4. Start only WPs whose dependencies are met. Use [00-COORDINATOR.md](work-packages/00-COORDINATOR.md) for gates. Keep at most three implementation chats active, plus one coordinator.
5. Ask Luna to return the required WP handoff. Review and merge its code or documentation changes through the normal repository workflow before launching dependent WPs that need those artifacts.

Prefer reusing a worker chat for a compatible next WP after the earlier WP is accepted. This avoids paying the shared-context cost repeatedly. Keep each WP's acceptance criteria and handoff separate. Parallel WPs should use separate chats and avoid overlapping files.

## What the files mean

- **MASTER.md** — shared project rules and constraints, including the Vuyko method-transfer requirement. Reference copy for maintaining the prompts; WP files contain their own copy so each one is standalone.
- **work-packages/00-COORDINATOR.md** — launch order, schedule gates, and a handoff checklist. It is not a task prompt.
- **work-packages/A01…G04** — the 47 implementation/research assignments. These are execution units, not a requirement for 46 PRs or 46 simultaneous chats.
- **csango-llm-luna-prompts.md** (repository root) — original consolidated prompt pack used to create the split files. Use the individual WP files for day-to-day execution.

## Status tracking

There is no automated status board yet. Keep status in each agent's WP handoff using exactly one of: `PASS`, `PARTIAL`, `BLOCKED`, or `SKIPPED`. Record the current owner/chat, branch or PR, dependencies, deliverables, test evidence, blockers, and next ready WPs. Update the relevant handoff in the repository when accepting the result.

The public repo exposes all committed prompt and status text. Do not commit restricted corpus data, private interview text, model weights, secrets, or unapproved generated outputs.


For the project's cost and agent-use rules, see [Agent execution](agent-execution.md).