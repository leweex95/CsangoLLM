"""Fixture-only tests for the pinned E05 provider."""

import hashlib
import json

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


def test_validation_report_only(tmp_path):
    row = {"id": "p", "group_id": "g", "split": "validation",
           "hu": "fixture source", "cs_text": "fixture target"}
    data = (json.dumps(row) + chr(10)).encode()
    (tmp_path / "validation.jsonl").write_bytes(data)
    manifest = {"dataset_version": "fixture", "validation": {
        "file": "validation.jsonl", "count": 1, "sha256": hashlib.sha256(data).hexdigest(),
    }}
    provider = OpenBaseProvider(engine=FakeEngine())
    result = benchmark_validation(tmp_path, manifest, provider, tmp_path / "report.json")
    assert result["run_kind"] == "fixture"
    assert result["failures"] == 0
    assert result["provider"]["revision"] == BASE_REVISION
    with pytest.raises(FileExistsError):
        benchmark_validation(tmp_path, manifest, provider, tmp_path / "report.json")
    row["split"] = "test"
    data = json.dumps(row).encode()
    (tmp_path / "validation.jsonl").write_bytes(data)
    manifest["validation"]["sha256"] = hashlib.sha256(data).hexdigest()
    with pytest.raises(ValueError):
        benchmark_validation(tmp_path, manifest, provider, tmp_path / "blocked.json")
