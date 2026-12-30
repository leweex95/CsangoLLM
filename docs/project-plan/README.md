# Luna work package prompts

Execution plan for the CsángóLLM PoC, due **January 15, 2027**.

## Launch a WP
1. Open a file in [work-packages](work-packages/).
2. Paste the entire standalone WP file into a fresh Luna chat. In a persistent chat, paste [MASTER.md](MASTER.md) once, then only each next assignment.
3. The repo URL is included: https://github.com/leweex95/CsangoLLM
4. Start only WPs with satisfied dependencies; use [00-COORDINATOR.md](work-packages/00-COORDINATOR.md) for sequencing and gates. Cap at one coordinator + three active implementation chats.
5. Require the WP handoff. Review/merge outputs through the normal repo workflow before dependent WPs consume them.

Reuse compatible worker chats after acceptance to reduce repeated context. Keep each WP's gate and handoff distinct. Parallel WPs need separate chats and non-overlapping ownership.

## Files
- [MASTER.md](MASTER.md): shared scope, rights, data-split, Vuyko transfer, evaluation, execution and cost rules. Standalone WP files embed this text.
- [00-COORDINATOR.md](work-packages/00-COORDINATOR.md): launch sequence, deadlines and return checklist; not an implementation task.
- [A01–H07 work packages](work-packages/): 54 assignments; not a requirement for 46 PRs or simultaneous workers.
- Continuous improvement extension, in dependency order: [H01](work-packages/H01-versioned-paired-dataset-releases.md), [H02](work-packages/H02-data-drift-and-retraining-decisions.md), [H03](work-packages/H03-gpu-training-orchestration.md), [H04](work-packages/H04-shared-evaluation-and-champion-selection.md), [H05](work-packages/H05-local-deployment-and-rollback.md), [H06](work-packages/H06-stakeholder-release-and-monitoring.md), [H07](work-packages/H07-continuous-improvement-acceptance.md).
- [Prompt index](../../csango-llm-luna-prompts.md): links to current canonical prompts. The original consolidated pack remains in Git history.

## Status tracking
No automated status board exists. Each accepted handoff records exactly one status: `PASS`, `PARTIAL`, `BLOCKED` or `SKIPPED`, plus owner/chat, branch/PR, dependencies, deliverables, tests, blockers and next ready WPs.

The public repo exposes committed text. Do not commit restricted source text, personal data, model weights, secrets or unapproved generated outputs. See [agent execution](../agent-execution.md).
