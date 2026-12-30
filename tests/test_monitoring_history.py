"""Synthetic-only tests for local monitoring history refresh."""

import copy
import json

import pytest
from test_g02_monitoring import fixture

from csango_llm.monitoring_history import append_report, cohort, validate_history


def append(rows, data=None, run="run-1", at="2026-12-29T12:00:00Z", kind="fixture"):
    return append_report(rows, data if data is not None else fixture(), "base", run_id=run,
                         run_kind=kind, generated_at=at)


def test_append_comparable_and_idempotent():
    first = append([])
    data = fixture()
    data["runs"]["base"]["summary"]["metrics"][0]["score"] = 39
    second = append(first, data, "run-2", "2026-12-29T13:00:00Z")
    assert len(first) == 1 and len(second) == 2
    assert second[1]["deltas"]["chrF++"] == -3
    assert second[1]["alerts"][0]["code"] == "regression"
    assert append(second, data, "run-2", "2026-12-29T13:00:00Z") == second
    assert "must never be exported" not in json.dumps(second)
    with pytest.raises(ValueError, match="different content"):
        append(second, fixture(), "run-2", "2026-12-29T13:00:00Z")


@pytest.mark.parametrize("change", ["manifest", "config", "dataset", "count", "metrics"])
def test_separate_cohorts(change):
    first = append([])
    data = fixture()
    summary = data["runs"]["base"]["summary"]
    if change == "manifest":
        data["manifest_sha256"] = "b" * 64
    elif change == "config":
        summary["model_config"] = "other"
    elif change == "dataset":
        summary["dataset_version"] = "fixture-v2"
    elif change == "count":
        data["runs"]["base"]["overall"]["count"] = 4
        for item in summary["metrics"]:
            item["denominator"] = 4
    else:
        summary["metrics"].pop()
    second = append(first, data, "run-2", "2026-12-29T13:00:00Z")
    assert cohort(second[0]) != cohort(second[1])
    assert second[1]["deltas"] == {} and second[1]["alerts"] == []


def test_reject_unsafe_history_and_test_split():
    first = append([])
    bad = copy.deepcopy(first)
    bad[0]["prediction"] = "private"
    with pytest.raises(ValueError):
        validate_history(bad, "fixture")
    with pytest.raises(ValueError):
        validate_history(first + first, "fixture")
    with pytest.raises(ValueError):
        append(first, kind="real")
    data = fixture()
    data["split"] = "test"
    with pytest.raises(ValueError, match="final test remains sealed"):
        append([], data)
    with pytest.raises(ValueError, match="precede"):
        append(first, run="earlier", at="2026-12-29T11:00:00Z")
