"""Build a private Kaggle notebook bundle from the tracked baseline source."""

import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination", type=Path)
parser.add_argument("--models", default="qwen17,qwen4")
parser.add_argument("--hashes", type=Path)
parser.add_argument("--selection", action="store_true")
args = parser.parse_args()
requested = args.models.split(",")
if any(name not in ("qwen17", "qwen4") for name in requested):
    parser.error("unknown model")
models = tuple(dict.fromkeys(("qwen17", *requested)))
hashes = json.loads(args.hashes.read_text(encoding="utf-8")) if args.hashes else {}
args.destination.mkdir(parents=True, exist_ok=False)
source = (Path(__file__).resolve().parents[1] / "notebooks/kaggle_paired_baseline.py").read_text(
    encoding="utf-8"
)
source = source.replace('SELECTED_MODELS = ("qwen17", "qwen4")', f"SELECTED_MODELS = {models!r}")
source = source.replace("EXPECTED_SHA256 = {}", f"EXPECTED_SHA256 = {hashes!r}")
source = source.replace("SELECTION_ENABLED = False", f"SELECTION_ENABLED = {args.selection!r}")
notebook = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}
    },
    "cells": [
        {
            "cell_type": "code",
            "id": "paired-baseline",
            "metadata": {},
            "outputs": [],
            "execution_count": None,
            "source": source.splitlines(keepends=True),
        }
    ],
}
(args.destination / "baseline.ipynb").write_text(json.dumps(notebook), encoding="utf-8")
metadata = {
    "id": "leventecsibi/csangollm-private-paired-baseline",
    "title": "CsangoLLM private paired baseline",
    "code_file": "baseline.ipynb",
    "language": "python",
    "kernel_type": "notebook",
    "is_private": True,
    "enable_gpu": True,
    "enable_internet": True,
    "machine_shape": "NvidiaTeslaT4",
    "dataset_sources": ["leventecsibi/csangollm-private-paired-v1"],
    "competition_sources": [],
    "kernel_sources": [],
    "model_sources": [],
}
(args.destination / "kernel-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
