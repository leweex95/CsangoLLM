"""Fixture-only tests for the pinned E05 provider."""


import pytest

from csango_llm.evaluation.providers.open_base import (
    BASE_MODEL,
    BASE_REVISION,
    OpenBaseProvider,
    Prediction,
    benchmark_validation,
    clean_translation,
)
from csango_llm.evaluation.runner import ModelConfig
from csango_llm.training.qlora import Config, messages


class FakeEngine:
    def predict(self, text: str) -> Prediction:
        return Prediction("fixture target", 1.0, 2)


def model_config(**changes):
    values = {"base_model": BASE_MODEL, "revision": BASE_REVISION, "adapter": None,
              "prompt": "{source}", "decoding": {}, "seed": 42}
    return ModelConfig(**(values | changes))


@pytest.mark.parametrize(("raw", "expected"), [
    ("  Szia!  ", "Szia!"),
    ("\x60\x60\x60text\nSzia!\n\x60\x60\x60", "Szia!"),
    ("A szöveg \x60jelekkel\x60.", "A szöveg \x60jelekkel\x60."),
])
def test_clean_translation(raw, expected):
    assert clean_translation(raw) == expected


def test_pinned_provider():
    provider = OpenBaseProvider(engine=FakeEngine())
    assert provider("Szia!", model_config()) == "fixture target"
    assert provider.metadata()["local_files_only"]
    assert messages("Szia!")[-1] == {"role": "user", "content": "Szia!"}
    for changes in ({"revision": "other"}, {"adapter": "adapter"}, {"seed": 1},
                    {"prompt": "Translate {source}"}, {"decoding": {"do_sample": True}}):
        with pytest.raises(ValueError):
            provider("Szia!", model_config(**changes))
    with pytest.raises(ValueError):
        OpenBaseProvider(Config(model_id="other"), engine=FakeEngine())
    with pytest.raises(ValueError):
        provider(" ", model_config())


def test_validation_report_only(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    frozen = {"protocol": {
        "base_model": BASE_MODEL, "base_revision": BASE_REVISION, "prompt": "{source}",
        "seed": 42, "decoding": {"do_sample": False, "max_new_tokens": 128},
        "comparisons": ["base", "mixed"],
    }}

    def open_validation(directory, manifest, sha, split):
        assert directory == tmp_path and manifest == frozen and sha == "trusted"
        assert split == "validation"
        return [{"id": "p", "group_id": "g", "hu": "fixture source",
                 "cs_text": "fixture target"}]

    monkeypatch.setitem(sys.modules, "csango_llm.evaluation.benchmark",
                        SimpleNamespace(open_split=open_validation))
    provider = OpenBaseProvider(engine=FakeEngine())
    result = benchmark_validation(tmp_path, frozen, "trusted", provider, tmp_path / "report.json")
    assert result["run_kind"] == "fixture"
    assert result["failures"] == 0
    assert result["provider"]["revision"] == BASE_REVISION
    assert result["records"][0]["prediction"] == "fixture target"
    with pytest.raises(FileExistsError):
        benchmark_validation(tmp_path, frozen, "trusted", provider, tmp_path / "report.json")
    frozen["protocol"]["prompt"] = "Translate {source}"
    with pytest.raises(ValueError, match="protocol"):
        benchmark_validation(tmp_path, frozen, "trusted", provider, tmp_path / "blocked.json")


def test_frozen_reader_integration(tmp_path):
    import importlib

    benchmark = pytest.importorskip("csango_llm.evaluation.benchmark")
    # E03 is an independent WP and may not yet be integrated.
    assert importlib.import_module("csango_llm.evaluation.benchmark") is benchmark
    row = {"id": "v", "hu": "fixture source", "cs_text": "fixture target"}
    test = {"id": "t", "hu": "sealed", "cs_text": "sealed"}
    assignments = [
        {"id": "v", "split": "validation", "group_id": "gv", "settlement": None,
         "rights_ref": "fixture", "quality_status": "accepted", "provenance_type": "attested",
         "dataset_version": "fixture"},
        {"id": "t", "split": "test", "group_id": "gt", "settlement": None,
         "rights_ref": "fixture", "quality_status": "accepted", "provenance_type": "attested",
         "dataset_version": "fixture"},
    ]
    import hashlib

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    audit = {"cross_split_groups": [], "confirmed_cross_split_duplicates": 0,
             "cross_split_review_candidates": [], "minimum_groups_met": True}
    manifest = {"dataset_version": "fixture", "input_kind": "sentence_pair",
                "assignment_sha256": sha(b"".join(benchmark.canonical(r) + b"\n"
                                                  for r in assignments)),
                "audit_sha256": sha(benchmark.canonical(audit) + b"\n"),
                "record_hashes": {r["id"]: benchmark.digest(r) for r in (row, test)}}
    files = {}
    for split, record in (("validation", row), ("test", test)):
        (tmp_path / split).mkdir()
        data = benchmark.canonical(record) + b"\n"
        (tmp_path / split / "records.jsonl").write_bytes(data)
        files[split] = {"sha256": sha(data), "count": 1}
    protocol = {"base_model": BASE_MODEL, "base_revision": BASE_REVISION,
                "prompt": "{source}", "seed": 42, "bootstrap": 10,
                "decoding": {"do_sample": False, "max_new_tokens": 128},
                "comparisons": ["base", "mixed"], "primary_metric": "chrF++",
                "guardrail": "fixture", "success_criterion": "fixture"}
    frozen = benchmark.freeze(assignments, manifest, audit, files, {"fixture"}, set(), protocol)
    provider = OpenBaseProvider(engine=FakeEngine())
    result = benchmark_validation(
        tmp_path, frozen, frozen["sha256"], provider, tmp_path / "out.json"
    )
    assert result["count"] == 1
    assert result["records"][0]["id"] == "v"
    with pytest.raises(ValueError, match="checksum"):
        benchmark_validation(tmp_path, frozen, "wrong", provider, tmp_path / "bad.json")


def test_model_view_rejects_brackets_before_provider(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    frozen = {"protocol": {"base_model": BASE_MODEL, "base_revision": BASE_REVISION,
              "prompt": "{source}", "seed": 42,
              "decoding": {"do_sample": False, "max_new_tokens": 128}, "comparisons": ["base"]}}
    rows = [{"id": "v", "group_id": "g", "hu": "source", "cs_text": "target [note]"}]
    monkeypatch.setitem(sys.modules, "csango_llm.evaluation.benchmark",
                        SimpleNamespace(open_split=lambda *args: rows))
    provider = OpenBaseProvider(engine=FakeEngine())
    with pytest.raises(ValueError, match="unverified_brackets"):
        benchmark_validation(tmp_path, frozen, "trusted", provider, tmp_path / "out.json")
    assert not (tmp_path / "out.json").exists()
    with pytest.raises(ValueError, match="unverified_brackets"):
        provider("source [note]", model_config())
