import pytest

from csango_llm.evaluation.providers.authored import score_proposals

PAIRS = [("alpha", "alpha"), ("beta", "gamma")]


def test_source_copy_runs_full_validation():
    receipt = score_proposals(PAIRS)
    result = receipt["result"]
    assert receipt["run_kind"] == "source_copy_sanity"
    assert result["failures"] == 0
    assert len(result["records"]) == len(PAIRS)
    assert all(m["denominator"] == len(PAIRS) for m in result["summary"]["metrics"])


def test_reference_predictions_and_failures():
    receipt = score_proposals(PAIRS, [target for _, target in PAIRS])
    scores = {m["metric"]: m["score"] for m in receipt["result"]["summary"]["metrics"]}
    assert scores == {"chrF++": 100.0, "TER": 0.0, "exact_match": 1.0, "lexical_f1": 1.0}
    assert score_proposals(PAIRS, ["", ""])["result"]["failures"] == len(PAIRS)


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError):
        score_proposals(PAIRS, ["one"])
    with pytest.raises(ValueError):
        score_proposals([("same", "a"), ("same", "b")])
    with pytest.raises(ValueError):
        score_proposals([])

