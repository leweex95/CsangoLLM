import hashlib
import json

import pytest

from csango_llm.evaluation.metrics import assessment, chrf_pp, ter
from csango_llm.evaluation.runner import ModelConfig, evaluate, load_validation, prompt_for


def fixture_data(tmp_path):
    rows = [
        {"id": "a", "group_id": "g", "split": "validation", "hu": "Szia", "cs_text": "Jó napot"}
    ]
    data = ("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n").encode()
    (tmp_path / "validation.jsonl").write_bytes(data)
    return {
        "dataset_version": "fixture",
        "validation": {
            "file": "validation.jsonl",
            "sha256": hashlib.sha256(data).hexdigest(),
            "count": 1,
        },
    }


def test_metrics():
    assert chrf_pp(["jó napot"], ["jó napot"]) == pytest.approx(100)
    assert ter(["b a"], ["a b"]) == pytest.approx(50)
    assert chrf_pp([""], ["a"]) == 0
    with pytest.raises(ValueError):
        assessment(3, [])


def test_validation_and_failure(tmp_path):
    manifest = fixture_data(tmp_path)
    config = ModelConfig("fixture", "v1", None, "{source}", {}, 42)

    def timeout(*_):
        raise TimeoutError

    report = evaluate(tmp_path, manifest, config, timeout)
    assert report["failures"] == 1
    assert report["records"][0]["failure"] == "timeout"
    assert report["summary"]["metrics"][0]["denominator"] == 1
    (tmp_path / "validation.jsonl").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        load_validation(tmp_path, manifest)


def test_split_and_prompt_guards(tmp_path):
    manifest = fixture_data(tmp_path)
    manifest["validation"]["file"] = "../test.jsonl"
    with pytest.raises(ValueError):
        load_validation(tmp_path, manifest)
    with pytest.raises(ValueError):
        prompt_for("{source} {source}", "x")


def test_domain_summary(tmp_path):
    manifest = fixture_data(tmp_path)
    config = ModelConfig("fixture", "v1", None, "{source}", {}, 42)
    result = evaluate(tmp_path, manifest, config, lambda *_: "Jó napot")
    assert result["domains"]["unknown"]["count"] == 1
    assert result["settlements"]["unknown"]["count"] == 1
