"""Console projection of synthetic Kaggle selection receipts."""

import json

import pytest

from deploy import console


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.mark.parametrize("selected", [False, True])
def test_manual_kaggle_receipt_without_drift(tmp_path, selected):
    job = tmp_path / "kaggle-fixture"
    job.mkdir()
    chosen = "b" * 64 if selected else None
    selection = {
        "decision": "promote_local" if selected else "retain_champion",
        "champion": "a" * 64,
        "baseline_kind": "unadapted_default",
        "selected": chosen,
        "count": 2,
        "groups": 2,
        "candidates": [{"model_identity": "b" * 64, "eligible": selected,
                        "macro_sentence_chrf_delta": 3, "latency_delta_ms": 1}],
    }
    write(job / "selection-decision.json", selection)
    result = {"selection": "selection-decision.json", "trigger": "manual",
              "dataset_version": "v1.0.0"}
    if selected:
        result.update(request="c" * 32 + ".request.json", release="d" * 64)
    write(job / "pipeline-result.json", result)
    receipt = console.continuous_receipt({"root": str(tmp_path)})
    assert receipt is not None
    assert receipt["trigger"] == "manual"
    assert receipt["retrain"] is None
    assert receipt["selected"] == chosen
    assert receipt["health"] == ("pending" if selected else "unavailable")
    assert receipt["baseline_kind"] == "unadapted_default"


def test_invalid_receipt_path_rejected(tmp_path):
    job = tmp_path / "kaggle-fixture"
    job.mkdir()
    write(job / "pipeline-result.json", {"selection": "../private.json", "trigger": "manual"})
    with pytest.raises(ValueError):
        console.continuous_receipt({"root": str(tmp_path)})
