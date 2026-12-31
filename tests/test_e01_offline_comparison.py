"""Synthetic tests for the offline E01 engine bridge. No model imports or downloads."""

import hashlib
import json

import pytest

from csango_llm.evaluation.benchmark import digest
from csango_llm.evaluation.offline_base_comparison import run_offline


def fixture(tmp_path):
    row = {"id": "fixture", "hu": "first", "cs_text": "alpha", "group_id": "g1",
           "settlement": "v", "split": "validation"}
    raw = (json.dumps(row) + "\n").encode()
    (tmp_path / "validation").mkdir()
    (tmp_path / "validation" / "records.jsonl").write_bytes(raw)
    frozen = {"protocol": {"base_model": "base-model", "base_revision": "a" * 40,
                           "prompt": "{source}", "decoding": {"do_sample": False},
                           "seed": 42, "bootstrap": 10},
              "dataset_version": "fixture", "files": {"validation": {
                  "sha256": hashlib.sha256(raw).hexdigest()}},
              "assignments": [{k: row[k] for k in ("id", "split", "group_id", "settlement")}],
              "record_hashes": {"fixture": digest(row)}}
    frozen["sha256"] = digest(frozen)
    spec = {"schema_version": 1, "max_examples": 10, "models": [
        {"name": "base", "model_id": "base-model", "revision": "a" * 40},
        {"name": "other", "model_id": "other-model", "revision": "b" * 40}]}
    return frozen, spec


def test_sequential_pinned_engines_and_validation_only(tmp_path):
    frozen, spec = fixture(tmp_path)
    live = []
    loaded = []

    class Engine:
        def __init__(self, config):
            assert not live
            loaded.append(config["model_id"])
            live.append(config["model_id"])
            self.identity = hashlib.sha256(json.dumps(
                ["unadapted", config["model_id"], config["revision"]]
            ).encode()).hexdigest()

        def __call__(self, prompt, decoding):
            assert prompt == "first" and decoding == {"do_sample": False}
            return "alpha"

        def __del__(self):
            live.pop()

    result = run_offline(tmp_path, frozen, frozen["sha256"], spec, digest(spec), Engine)
    assert loaded == ["base-model", "other-model"]
    assert not live
    assert result["test_accessed"] is False
    assert result["runs"]["other"]["failures"] == 0
    assert not (tmp_path / "test").exists()


def test_bad_checksums_do_not_load_engines(tmp_path):
    frozen, spec = fixture(tmp_path)

    def forbidden(_):
        pytest.fail("engine loaded before validation")

    with pytest.raises(ValueError):
        run_offline(tmp_path, frozen, frozen["sha256"], spec, "bad", forbidden)
    with pytest.raises(ValueError):
        run_offline(tmp_path, frozen, "bad", spec, digest(spec), forbidden)


def test_wrong_engine_identity_invalidates_run(tmp_path):
    frozen, spec = fixture(tmp_path)

    class WrongEngine:
        identity = "wrong"

    with pytest.raises(RuntimeError, match="identity verification"):
        run_offline(tmp_path, frozen, frozen["sha256"], spec, digest(spec), lambda _: WrongEngine())
