"""Self-authored aggregate monitoring fixtures only."""

import copy

import pytest

from csango_llm.monitoring import build_report


def fixture():
    return {
        "run_kind": "fixture",
        "manifest_sha256": "a" * 64,
        "split": "validation",
        "runs": {
            "base": {
                "summary": {
                    "run_id": "base",
                    "dataset_version": "fixture-v1",
                    "split": "validation",
                    "model_config": '{"revision":"one"}',
                    "latency_ms": 12,
                    "metrics": [
                        {"metric": "chrF++", "score": 42, "denominator": 3},
                        {"metric": "TER", "score": 60, "denominator": 3},
                    ],
                },
                "overall": {"count": 3, "failures": 0},
                "records": [{"prediction": "must never be exported"}],
            }
        },
    }


def report(data, previous=None, at="2026-12-29T12:00:00Z"):
    return build_report(data, "base", run_id="run-1", run_kind="fixture",
                        generated_at=at, previous=previous)


def test_projection_and_direction():
    first = report(fixture())
    assert first["deltas"] == {} and first["alerts"] == []
    assert "records" not in first and "prediction" not in str(first)
    changed = fixture()
    changed["runs"]["base"]["summary"]["metrics"][0]["score"] = 39
    changed["runs"]["base"]["summary"]["metrics"][1]["score"] = 66
    second = report(changed, first, "2026-12-29T13:00:00Z")
    assert second["deltas"] == {"chrF++": -3, "TER": 6}
    assert {a["metric"] for a in second["alerts"]} == {"chrF++", "TER"}


@pytest.mark.parametrize("change", ["manifest", "config", "split", "count", "kind", "metrics"])
def test_incomparable(change):
    first = report(fixture())
    data = fixture()
    summary = data["runs"]["base"]["summary"]
    if change == "manifest":
        data["manifest_sha256"] = "b" * 64
    elif change == "config":
        summary["model_config"] = '{"revision":"two"}'
    elif change == "split":
        data["split"] = summary["split"] = "test"
    elif change == "count":
        data["runs"]["base"]["overall"]["count"] = 4
        for metric in summary["metrics"]:
            metric["denominator"] = 4
    elif change == "kind":
        first["run_kind"] = "real"
    else:
        summary["metrics"].pop()
    with pytest.raises(ValueError):
        report(data, first, "2026-12-29T13:00:00Z")


def test_invalid_values_and_time():
    data = fixture()
    data["runs"]["base"]["summary"]["metrics"][0]["score"] = float("nan")
    with pytest.raises(ValueError):
        report(data)
    with pytest.raises(ValueError):
        report(fixture(), report(fixture()))
    with pytest.raises(ValueError):
        report(fixture(), at="2026-12-29")
    data = copy.deepcopy(fixture())
    data["runs"]["base"]["overall"]["failures"] = 4
    with pytest.raises(ValueError):
        report(data)
