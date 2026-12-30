"""Fixture-only tests for the E01 candidate comparison."""

import json
from pathlib import Path

import pytest

from docs.models import hu_mistral


def fixture_result():
    return {
        "model_id": hu_mistral.MODEL,
        "revision": hu_mistral.REVISION,
        "cases": [
            {"case": i, "category": category, "output": "", "passed": False}
            for i, (category, _, _) in enumerate(hu_mistral.hu_eval.CASES, 1)
        ],
    }


def test_summary_uses_reviewed_baseline_and_hides_outputs():
    path = Path(hu_mistral.__file__).with_name("hu-review.json")
    baseline = json.loads(path.read_text(encoding="utf-8"))
    summary = hu_mistral.summarize(fixture_result(), baseline, [1, 7])
    assert summary["cases"] == 30
    assert summary["candidate_automatic_by_category"] == {}
    assert summary["candidate_reviewed_by_category"] == {"grammar": 1, "comprehension": 1}
    assert sum(summary["baseline_reviewed_by_category"].values()) == 22
    assert "output" not in json.dumps(summary)


@pytest.mark.parametrize("ids", [[0], [31], [1, 1], [True]])
def test_invalid_review_ids(ids):
    with pytest.raises(ValueError):
        hu_mistral.reviewed_counts(ids)


def test_rejects_misaligned_or_wrong_checkpoint():
    baseline = {"passing_case_ids": {hu_mistral.BASELINE: []}}
    result = fixture_result()
    result["cases"][0]["case"] = 2
    with pytest.raises(ValueError, match="alignment"):
        hu_mistral.summarize(result, baseline)
    result = fixture_result()
    result["revision"] = "other"
    with pytest.raises(ValueError, match="checkpoint"):
        hu_mistral.summarize(result, baseline)


def test_rejects_inconsistent_automatic_score():
    result = fixture_result()
    result["cases"][0]["passed"] = True
    with pytest.raises(ValueError, match="score"):
        hu_mistral.summarize(result, {"passing_case_ids": {hu_mistral.BASELINE: []}})


def test_native_template_options():
    assert hu_mistral.hu_eval.template_options(hu_mistral.MODEL) == {}
    assert hu_mistral.hu_eval.template_options(hu_mistral.BASELINE) == {"enable_thinking": False}


def test_mistral_uses_native_template_without_qwen_options():
    class Tensor:
        def to(self, device):
            assert device == "cuda"
            return self

    class Tokenizer:
        def apply_chat_template(self, messages, **kwargs):
            assert messages == [{"role": "user", "content": "Szia"}]
            assert kwargs == {
                "tokenize": True, "add_generation_prompt": True,
                "return_tensors": "pt", "return_dict": False,
            }
            return Tensor()

    encoded = hu_mistral.hu_eval.encode_prompt(Tokenizer(), hu_mistral.MODEL, "Szia")
    assert isinstance(encoded, Tensor)
