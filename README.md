# CsángóLLM

A time-boxed proof of concept for standard Hungarian → Northern Csángó translation, using attested linguistic material, carefully labelled synthetic augmentation, parameter-efficient fine-tuning, evaluation and a small web demo.

## Start here

Read [the project plan guide](docs/project-plan/README.md). It explains exactly how to launch the prompts.

- [Shared Luna instructions](docs/project-plan/MASTER.md)
- [Coordinator guide and launch order](docs/project-plan/work-packages/00-COORDINATOR.md)
- [All 47 work package prompts](docs/project-plan/work-packages/)
- [Prompt index](csango-llm-luna-prompts.md)

## Running a work package

Open one WP file and paste the **entire file** into a new Luna chat. It contains the shared instructions and the single assignment. The repository URL is already included:

`https://github.com/leweex95/CsangoLLM`

Run only work whose prerequisites are ready; see the coordinator guide. Limit execution to one coordinator plus at most three active implementation chats. Ask each chat for its WP handoff, then review and merge the resulting work through the repo's normal workflow.

## Scope and deadline

The PoC target date is **January 15, 2027**. The project prioritizes a real, measurable end-to-end demonstration. Corpus access, reuse rights, free GPU availability, and model quality are not assumed and must be verified.

Do not commit restricted source text, personal data, credentials, model weights, or datasets unless their distribution is explicitly permitted. See the shared instructions for data and rights handling.

## Current implementation status

Prompt planning only. No corpus connector, model training, evaluation run, or live translator has been completed yet. Track accepted WP handoffs in the repository as work begins.

## Development

Use Python 3.11.

```sh
python -m venv .venv
# Activate the environment using your shell's activation command.
python -m pip install -e ".[dev]"
python -m ruff check .
python -m pyright
python -m pytest
```

Optional ml and web extras are reserved for their assigned work packages. CPU CI installs only dev dependencies. Package modules live in src/csango_llm/, the demo in web/, tests in tests/, and handoffs in docs/work-packages/. A02 owns contracts/ and schema fixtures.