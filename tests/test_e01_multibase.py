"""Synthetic frozen validation tests for multi-base comparison."""

import hashlib
import json

import pytest

from csango_llm.evaluation.base_comparison import compare_bases
from csango_llm.evaluation.benchmark import digest


def fixture(tmp_path):
    rows = [
        {"id": "a", "hu": "first", "cs_text": "alpha", "group_id": "g1",
         "settlement": "v", "split": "validation"},
        {"id": "b", "hu": "second", "cs_text": "beta", "group_id": "g2",
         "settlement": "v", "split": "validation"},
    ]
    raw = ("\n".join(json.dumps(r) for r in rows) + "\n").encode()
    folder = tmp_path / "validation"
    folder.mkdir()
    (folder / "records.jsonl").write_bytes(raw)
    protocol = {
        "base_model": "base-model", "base_revision": "a" * 40,
        "prompt": "{source}", "decoding": {"do_sample": False}, "seed": 42, "bootstrap": 100,
    }
    frozen = {
        "protocol": protocol, "dataset_version": "fixture",
        "files": {"validation": {"sha256": hashlib.sha256(raw).hexdigest()}},
        "assignments": [{k: r[k] for k in ("id", "split", "group_id", "settlement")}
                        for r in rows],
        "record_hashes": {r["id"]: digest(r) for r in rows},
    }
    frozen["sha256"] = digest(frozen)
    spec = {"schema_version": 1, "max_examples": 10, "models": [
        {"name": "base", "model_id": "base-model", "revision": "a" * 40},
        {"name": "other", "model_id": "other-model", "revision": "b" * 40},
    ]}
    return frozen, spec


def test_paired_validation_only(tmp_path):
    frozen, spec = fixture(tmp_path)
    seen = []

    def base(prompt, config):
        seen.append((prompt, config))
        return "wrong"

    def other(prompt, config):
        seen.append((prompt, config))
        return {"first": "alpha", "second": "beta"}[prompt]

    result = compare_bases(tmp_path, frozen, frozen["sha256"], spec, digest(spec),
                           {"base": base, "other": other})
    assert result["test_accessed"] is False
    assert result["runs"]["other"]["corpus_chrf_pp"] == 100
    assert result["paired"]["other"]["mean_sentence_chrf_pp_minus_base"] > 0
    assert result["paired"]["other"]["replicates"] == 100
    assert [p for p, _ in seen] == ["first", "second", "first", "second"]
    assert all(c.adapter is None and c.seed == 42 for _, c in seen)
    assert not (tmp_path / "test").exists()


def test_bounds_and_checksum_fail_before_inference(tmp_path):
    frozen, spec = fixture(tmp_path)
    models = {"base": lambda *_: "x", "other": lambda *_: "y"}
    with pytest.raises(ValueError):
        compare_bases(tmp_path, frozen, frozen["sha256"], spec, "bad", models)
    spec["max_examples"] = 1
    with pytest.raises(ValueError):
        compare_bases(tmp_path, frozen, frozen["sha256"], spec, digest(spec), models)


def test_failed_engine_remains_in_denominator(tmp_path):
    frozen, spec = fixture(tmp_path)

    def fail(*_):
        raise TimeoutError

    result = compare_bases(tmp_path, frozen, frozen["sha256"], spec, digest(spec),
                           {"base": fail, "other": lambda *_: "alpha"})
    assert result["runs"]["base"]["failures"] == 2
    assert result["runs"]["base"]["count"] == 2
    assert result["runs"]["base"]["corpus_chrf_pp"] == 0
