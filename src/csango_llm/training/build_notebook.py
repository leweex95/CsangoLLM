"""Generate the self-contained Kaggle notebook from the canonical runner and A02 schema."""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def notebook() -> dict:
    runner = (ROOT / "src/csango_llm/training/qlora.py").read_text(encoding="utf-8")
    # Keep the Kaggle export self-contained while sharing the canonical guard.
    normalizer = (ROOT / "src/csango_llm/data/processing/normalize.py").read_text(encoding="utf-8")
    helpers = [ast.get_source_segment(normalizer, node) for node in ast.parse(normalizer).body
               if isinstance(node, ast.FunctionDef) and node.name in {"clean", "model_text"}]
    marker = "from csango_llm.data.processing.normalize import model_text"
    if len(helpers) != 2 or not all(helpers) or runner.count(marker) != 1:
        raise ValueError("Cannot inline model text guard")
    runner = runner.replace(marker, "\n\n".join(h for h in helpers if h))
    schema = (ROOT / "contracts/sentence_pair.schema.json").read_text(encoding="utf-8")
    cells = []

    def add(kind: str, source: str) -> None:
        cell = {"cell_type": kind, "id": f"cell-{len(cells):02}", "metadata": {},
                "source": source.splitlines(keepends=True)}
        if kind == "code":
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    add("markdown", "# CsángóLLM QLoRA smoke\n\n"
        "Private, synthetic-only, two-step T4 run. No corpus is attached. "
        "The generated target strings are Hungarian placeholders, with no dialect claim.\n")
    add("code", "import os\nimport subprocess\nimport sys\n\n"
        "os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'\n"
        "os.environ['HF_HOME'] = '/tmp/csango-hf'\n"
        "os.environ['CUDA_VISIBLE_DEVICES'] = '0'\n"
        "os.environ['TOKENIZERS_PARALLELISM'] = 'false'\n"
        "subprocess.run([sys.executable, '-m', 'pip', 'install', '-q',\n"
        "    'transformers==4.57.3', 'peft==0.18.0', 'accelerate==1.12.0',\n"
        "    'bitsandbytes==0.49.1', 'jsonschema==4.25.1'], check=True)\n")
    add("code", "%%writefile /kaggle/working/qlora.py\n" + runner)
    add("code", "from pathlib import Path\n\n"
        f"schema = '''{schema}'''\n"
        "Path('/kaggle/working/sentence_pair.schema.json').write_text(schema, encoding='utf-8')\n")
    add("code", "subprocess.run([sys.executable, '/kaggle/working/qlora.py',\n"
        "    '--make-fixture', '/kaggle/working/e05-fixture'], check=True)\n"
        "subprocess.run([sys.executable, '/kaggle/working/qlora.py',\n"
        "    '--manifest', '/kaggle/working/e05-fixture/manifest.json',\n"
        "    '--schema', '/kaggle/working/sentence_pair.schema.json',\n"
        "    '--output', '/kaggle/working/e05-smoke', '--mode', 'fixture', '--smoke'],\n"
        "    check=True)\n")
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
        "cells": cells}


def main() -> None:
    target = ROOT / "notebooks/qlora_kaggle.ipynb"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(notebook(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
