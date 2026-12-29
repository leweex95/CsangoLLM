import copy
import json
from pathlib import Path

import pytest

from csango_llm.training.smoke import verify

ROOT = Path(__file__).resolve().parents[1]


def evidence():
    path = ROOT / "docs/training/training_smoke_manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_recorded_smoke():
    verify(evidence(), ROOT)


@pytest.mark.parametrize("field,value", [
    ("checkpoint_reloaded", False), ("adapter_updated", False),
    ("losses", [float("nan"), 1.0]), ("inference_new_tokens", 0),
])
def test_reject_incomplete_evidence(field, value):
    report = copy.deepcopy(evidence())
    report[field] = value
    with pytest.raises(ValueError):
        verify(report, ROOT)


def test_reject_wrong_runner():
    report = evidence()
    report["identity"]["runner_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="runner"):
        verify(report, ROOT)
