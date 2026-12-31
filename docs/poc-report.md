# PoC technical report — working draft

## Problem and scope

Northern Csángó translation has scarce aligned material and substantial variation. The project explores a bounded Hungarian-to-dialect pipeline with documented provenance, train-only retrieval and lightweight adaptation. [Architecture](architecture.md) shows the data and inference boundaries.

## Evidence to date

| Evidence | Result | Interpretation |
| --- | --- | --- |
| [B02](work-packages/B02.md), [B07](work-packages/B07.md) | 18 interviews acquired for internal research; 767 cleaned source candidates partitioned | Source-only inventory, with 11 quarantined endpoints. Linguistic and reuse approval remain open. |
| [C04](work-packages/C04.md) | 218 Hungarian concepts across eight domains | Prioritized terminology prompts, with no established Csángó equivalents. |
| [E01](work-packages/E01.md) | 4B development score 22/30; full gate failed | Provisional model choice. No claim of translation quality. |
| [E07](work-packages/E07.md) | Two synthetic optimizer steps and successful reload on a free T4 | Pipeline smoke only; 79.273 seconds including loading and reload. |
| [F05](deployment/feasibility.md) | Local 4B and 1.7B CPU smoke completed | Loopback feasibility, with variable latency and unverified GGUF lineage. |

## Experiment design

Compare the same base checkpoint with authentic-only and mixed-data adapters when approved data and free compute are available. Select on validation, reserve the sealed test for the predeclared final comparison, and report paired metrics and semantic review. Retrieval versus no retrieval is a bounded pilot. Missing human review and synthetic modern targets limit interpretation.

## Reproduction

From the repository root with Python 3.11:

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH = "src"
python -m pytest tests/test_b07_splits.py tests/test_e02_eval.py -q
python -m csango_llm.training.qlora --make-fixture artifacts/report-fixture
python -m pytest tests/test_e06_training.py -q
python -m csango_llm.training.smoke docs/training/training_smoke_manifest.json
python -m csango_llm.api --mock --port 8000 --origin http://localhost:8080
```

Fixture creation and the focused tests run on CPU. The QLoRA smoke command in the training guide requires a free T4 and trains a synthetic adapter. Use new output directories. [Training instructions](training/qlora.md) describe approved real runs, runtime dependencies and resume. [Frontend instructions](../web/translator/README.md) describe the Node build and mock UI. The mock echoes input and does not translate. [Local deployment](deployment/feasibility.md) documents the separate CPU server and measured benchmark commands.

## Open work

B08 needs reviewed pairs and action-specific rights. E01's quality gate, E03's real benchmark, E05's validation run, E09's mixed training and E10's comparison remain open. F07 and G04 require final acceptance. No native-level quality, model release or public deployment is claimed. Final results and cost accounting will be updated from actual receipts.

## Current integration status

The private v1.1.0 research snapshot contains 271 training pairs, 42 validation
pairs and 97 sealed test pairs. Hungarian inputs are model-proposed and bulk
accepted as weak labels. The 42 validation pairs form one connected group.
Two Qwen adapters were trained on free Kaggle T4 hardware. Local re-scoring
found +3.69 and +0.37 mean sentence chrF++ points against the unadapted 1.7B
baseline. The 4B run lacks a separate 4B baseline for isolating adaptation gains.
The grouped uncertainty interval could not be estimated, so neither qualified
for promotion. No champion is serving. See the [execution ledger](execution-ledger.md)
for the run and selection evidence.

The [TextGenHub probe](textgenhub-probe.md) passed a real synthetic connectivity
request. Model identity and a scored GPT baseline remain unverified. The H07
loop passes with synthetic fixtures. A real deployment and final benchmark remain
open pending independent validation groups and a qualifying candidate.
