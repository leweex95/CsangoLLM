"""Synthetic-only checks of training and evaluation model boundaries."""

import hashlib
import json

import pytest

from csango_llm.evaluation.runner import ModelConfig, evaluate, load_validation, prompt_for
from csango_llm.training.build_notebook import ROOT
from csango_llm.training.qlora import Config, load_splits, make_fixture, messages, sha256


@pytest.mark.parametrize("field", ["hu", "cs_text"])
def test_training_rejects_unresolved_brackets(tmp_path, field):
    manifest = make_fixture(tmp_path)
    info = json.loads(manifest.read_text(encoding="utf-8"))
    path = tmp_path / "train.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0][field] += " [unreviewed]"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    info["files"]["train"]["sha256"] = sha256(path)
    manifest.write_text(json.dumps(info), encoding="utf-8")
    with pytest.raises(ValueError, match="unverified_brackets"):
        load_splits(manifest, ROOT / "contracts/sentence_pair.schema.json", "fixture", Config())
    with pytest.raises(ValueError, match="unverified_brackets"):
        messages("source", "target [note]")


@pytest.mark.parametrize("field", ["hu", "cs_text"])
def test_evaluation_checks_before_calling_model(tmp_path, field):
    row = {"id": "fixture", "group_id": "g", "split": "validation", "hu": "source",
           "cs_text": "target", "cs_raw": "target [editor evidence]"}
    row[field] += " [note]"
    data = (json.dumps(row) + "\n").encode()
    (tmp_path / "validation.jsonl").write_bytes(data)
    manifest = {"dataset_version": "fixture", "validation": {"file": "validation.jsonl",
                "sha256": hashlib.sha256(data).hexdigest(), "count": 1}}
    calls = []
    config = ModelConfig("fixture", "v1", None, "{source}", {}, 42)
    with pytest.raises(ValueError, match="unverified_brackets"):
        evaluate(tmp_path, manifest, config, lambda *args: calls.append(args) or "target")
    assert not calls
    assert (tmp_path / "validation.jsonl").read_bytes() == data


def test_evaluation_allows_raw_evidence_but_rejects_bracketed_prediction(tmp_path):
    row = {"id": "fixture", "group_id": "g", "split": "validation", "hu": "source",
           "cs_text": "target", "cs_raw": "target [editor evidence]"}
    data = (json.dumps(row) + "\n").encode()
    (tmp_path / "validation.jsonl").write_bytes(data)
    manifest = {"dataset_version": "fixture", "validation": {"file": "validation.jsonl",
                "sha256": hashlib.sha256(data).hexdigest(), "count": 1}}
    assert load_validation(tmp_path, manifest)[0]["cs_raw"] == row["cs_raw"]
    config = ModelConfig("fixture", "v1", None, "{source}", {}, 42)
    report = evaluate(tmp_path, manifest, config, lambda *_: "target [note]")
    assert report["records"][0]["failure"] == "model_error"
    assert report["records"][0]["prediction"] == ""
    with pytest.raises(ValueError, match="unverified_brackets"):
        prompt_for("{source}", "source [note]")
