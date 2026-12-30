"""Build a private Kaggle notebook bundle from the tracked baseline source."""

import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination", type=Path)
args = parser.parse_args()
args.destination.mkdir(parents=True, exist_ok=False)
source = (Path(__file__).resolve().parents[1] / "notebooks/kaggle_paired_baseline.py").read_text(
    encoding="utf-8"
)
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
