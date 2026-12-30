import json

import pytest

from csango_llm.data.releases.official import release_dataset
from csango_llm.orchestration.runner import configurations, github_request


def test_release_requires_all_frozen_splits(tmp_path):
    rows = [
        {"id": str(i), "split": split, "source": "fixture " + str(i)}
        for i, split in enumerate(("train", "validation", "test"))
    ]
    labels = {
        r["id"]: {"status": "reviewed", "translation": "translation " + r["id"], "tags": []}
        for r in rows
    }
    payload = {
        "schema_version": 1,
        "release_version": "v1.0.0",
        "lexicon": rows,
        "entries": labels,
        "counts": dict.fromkeys(("train", "validation", "test"), 1),
    }
    frozen = {r["id"]: {"split": r["split"], "group_id": r["id"]} for r in rows}
    with pytest.raises(ValueError):
        release_dataset(payload, frozen, {"2"}, tmp_path)
    with pytest.raises(ValueError):
        release_dataset(payload, frozen | {"2": {"split": "train"}}, set(), tmp_path)
    result = release_dataset(payload, frozen, set(), tmp_path)
    assert result["counts"]["test"] == 1
    from csango_llm.training.research_data import load

    _, validation, _ = load(tmp_path / "v1.0.0" / "manifest.json")
    assert validation[0]["hu"] == "translation 1"
    assert json.loads((tmp_path / "v1.0.0.receipt.json").read_bytes()) == result
    with pytest.raises(FileExistsError):
        release_dataset(payload, frozen, set(), tmp_path)


def test_model_selection_always_includes_default():
    assert [r["name"] for r in configurations("models:qwen4")] == ["qwen17", "qwen4"]
    with pytest.raises(ValueError):
        configurations("models:unknown")
    run = {
        "event": "workflow_dispatch",
        "conclusion": "success",
        "head_branch": "master",
        "head_sha": "a" * 40,
        "actor": {"login": "owner"},
        "path": ".github/workflows/continuous-training-request.yml",
        "display_title": "csango-training-models-qwen4",
    }
    assert github_request(run, "a" * 40, "owner") == "models:qwen4"
