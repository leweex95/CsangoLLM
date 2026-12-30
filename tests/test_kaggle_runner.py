import hashlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from csango_llm.orchestration import kaggle_runner


def test_private_preflight_rejects_public_destinations(tmp_path, monkeypatch):
    dataset = SimpleNamespace(ref=kaggle_runner.DATASET, is_private=False)
    api = SimpleNamespace(dataset_list=lambda **kwargs: [dataset])
    monkeypatch.setitem(sys.modules, "kaggle", SimpleNamespace(api=api))
    with pytest.raises(ValueError, match="dataset is not verified private"):
        kaggle_runner.verify_private(tmp_path)
    dataset.is_private = True

    def cli(*args, **kwargs):
        (Path(args[4]) / "kernel-metadata.json").write_text(
            json.dumps({"id": kaggle_runner.KERNEL, "is_private": False}), encoding="utf-8"
        )

    monkeypatch.setattr(kaggle_runner, "cli", cli)
    with pytest.raises(ValueError, match="notebook is not verified private"):
        kaggle_runner.verify_private(tmp_path)


def snapshot(path: Path, validation: bool = True):
    path.mkdir(parents=True)
    hashes = {}
    for split in ("train", "validation"):
        rows = (
            []
            if split == "validation" and not validation
            else [
                {
                    "id": split,
                    "group_id": split,
                    "split": split,
                    "hu": split + " input",
                    "cs_text": split + " output",
                    "label_strength": "weak",
                }
            ]
        )
        data = "".join(json.dumps(row) + "\n" for row in rows).encode()
        (path / (split + ".jsonl")).write_bytes(data)
        hashes[split] = hashlib.sha256(data).hexdigest()
    (path / "manifest.json").write_text(
        json.dumps(
            {
                "kind": "private_weak_research",
                "version": "v1",
                "sha256": hashes,
                "counts": {"train": 1, "validation": int(validation)},
                "test_payload_accessed": False,
            }
        ),
        encoding="utf-8",
    )


def test_kaggle_runner_requires_paired_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    private = tmp_path / "CsangoLLM/private-data"
    snapshot(private / "snapshot", validation=False)
    with pytest.raises(ValueError, match="paired validation"):
        kaggle_runner.execute(private / "snapshot", private / "operations", "qwen17")


def test_kaggle_runner_stages_selected_models_and_registers(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    private = tmp_path / "CsangoLLM/private-data"
    snapshot(private / "snapshot")
    mlflow = tmp_path / "CsangoLLM/mlflow/venv/Scripts/python.exe"
    mlflow.parent.mkdir(parents=True)
    mlflow.touch()
    calls = []

    def cli(*args, **kwargs):
        calls.append(args[:2])
        if args[:2] == ("kernels", "status"):
            return "COMPLETE"
        if args[:2] == ("kernels", "push"):
            notebook = json.loads((Path(args[3]) / "baseline.ipynb").read_text(encoding="utf-8"))
            source = "".join(notebook["cells"][0]["source"])
            assert "SELECTED_MODELS = ('qwen17', 'qwen4')" in source
            assert "EXPECTED_SHA256 = {'train':" in source
            return "Kernel version 3 successfully pushed"
        if args[:2] == ("kernels", "output"):
            out = Path(args[args.index("-p") + 1])
            for name in ("qwen17", "qwen4"):
                (out / name).mkdir(parents=True)
                (out / name / "report.json").write_text("{}", encoding="utf-8")
        return ""

    real_run = subprocess.run

    def run(command, **kwargs):
        if command[0] == str(mlflow):
            assert kwargs["env"]["PYTHONUTF8"] == "1"
            assert kwargs["env"]["PYTHONIOENCODING"] == "utf-8"
            calls.append(("register", "diagnostics"))
            return subprocess.CompletedProcess(command, 0)
        return real_run(command, **kwargs)

    monkeypatch.setattr(kaggle_runner, "cli", cli)
    monkeypatch.setattr(kaggle_runner, "verify_private", lambda root: None)
    monkeypatch.setattr(kaggle_runner.subprocess, "run", run)
    job = kaggle_runner.execute(private / "snapshot", private / "operations", "qwen4")
    assert job.is_dir() and ("register", "diagnostics") in calls
    assert ("datasets", "version") in calls
    assert not (private / "operations/kaggle-training.lock").exists()
