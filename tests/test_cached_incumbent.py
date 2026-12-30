"""Synthetic tests for CPU-only incumbent collection and preflight."""

import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from csango_llm.deployment.local import sha
from csango_llm.selection.incumbent import build_envelope, collect_cached
from csango_llm.selection.kaggle_promotion import PROTOCOL


def test_incumbent_collection_uses_only_validation(tmp_path):
    root = tmp_path / "root"
    run = root / "run"
    run.mkdir(parents=True)
    (run / "training_report.json").write_text("fixture", encoding="utf-8")
    identity = sha(run / "training_report.json")
    (root / "champion.json").write_text(json.dumps({"release": "a" * 64}), encoding="utf-8")
    rows = [{"id": "a", "hu": "fixture source", "cs_text": "fixture target"}]
    data = {"manifest_sha256": "b" * 64}

    class Engine:
        def __init__(self, path):
            assert path == run
            self.identity = identity

        def __call__(self, prompt, decoding):
            assert prompt == "fixture source"
            assert decoding == PROTOCOL["decoding"]
            return "fixture output"

    loaded = ([], rows, data)
    with patch("csango_llm.selection.incumbent.manifest",
               return_value={"run": "run", "model_identity": identity}), patch(
        "csango_llm.selection.incumbent.load", return_value=loaded
    ), patch("csango_llm.selection.promotion.load", return_value=loaded):
        envelope = build_envelope(tmp_path / "snapshot", root, Engine)
    assert envelope["model_identity"] == identity
    assert envelope["protocol"] == PROTOCOL
    assert envelope["records"][0]["failed"] is False
    assert not (tmp_path / "snapshot" / "test").exists()


def test_failed_incumbent_is_rejected(tmp_path):
    root = tmp_path / "root"
    run = root / "run"
    run.mkdir(parents=True)
    (run / "training_report.json").write_text("fixture", encoding="utf-8")
    identity = sha(run / "training_report.json")
    (root / "champion.json").write_text(json.dumps({"release": "a" * 64}), encoding="utf-8")
    loaded = ([], [{"id": "a", "hu": "source", "cs_text": "target"}],
              {"manifest_sha256": "b" * 64})

    class Engine:
        def __init__(self, path):
            self.identity = identity

        def __call__(self, *_):
            raise RuntimeError("fixture failure")

    with patch("csango_llm.selection.incumbent.manifest",
               return_value={"run": "run", "model_identity": identity}), patch(
        "csango_llm.selection.incumbent.load", return_value=loaded
    ), patch("csango_llm.selection.promotion.load", return_value=loaded):
        with pytest.raises(ValueError, match="failed or is incomplete"):
            build_envelope(tmp_path / "snapshot", root, Engine)


def test_child_is_offline_cpu_and_private(tmp_path):
    private = tmp_path / "CsangoLLM" / "private-data"
    private.mkdir(parents=True)
    output = private / "envelope.json"

    def run(command, **kwargs):
        assert kwargs["env"]["CUDA_VISIBLE_DEVICES"] == ""
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        assert kwargs["env"]["TRANSFORMERS_OFFLINE"] == "1"
        assert kwargs["timeout"] > 0
        Path(command[-1]).write_text('{"fixture":true}', encoding="utf-8")
        return subprocess.CompletedProcess(command, 0)

    with patch.dict(os.environ, {"LOCALAPPDATA": str(tmp_path)}), patch(
        "csango_llm.selection.incumbent.subprocess.run", side_effect=run
    ):
        assert collect_cached(private / "snapshot", private, output) == {"fixture": True}
        with pytest.raises(ValueError):
            collect_cached(private / "snapshot", private, output)


def test_child_failure_is_closed(tmp_path):
    private = tmp_path / "CsangoLLM" / "private-data"
    private.mkdir(parents=True)
    with patch.dict(os.environ, {"LOCALAPPDATA": str(tmp_path)}), patch(
        "csango_llm.selection.incumbent.subprocess.run",
        return_value=subprocess.CompletedProcess([], 1),
    ):
        with pytest.raises(RuntimeError, match="no Kaggle upload"):
            collect_cached(private / "snapshot", private, private / "envelope.json")
