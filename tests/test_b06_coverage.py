import pytest

from csango_llm.linguistics.lexicon.coverage import coverage


def test_coverage_separates_evidence_and_frequency():
    rows = [{"observed_form": "a", "frequency": 4}, {"observed_form": "b", "frequency": 1}]
    mapping = {"observed_form": "a", "status": "inferred",
               "hungarian_equivalence": "fixture", "evidence_ref": "fixture"}
    result = coverage(rows, [mapping, mapping | {"status": "documented"}])
    assert result["by_status"]["documented"] == {"forms": 1, "tokens": 4}
    assert result["by_status"]["independently_verified"]["forms"] == 0
    assert result["unmapped_forms"] == 1
    with pytest.raises(ValueError, match="independent"):
        coverage(rows, [mapping | {"status": "independently_verified"}])


def test_reject_unknown_and_duplicate_forms():
    row = {"observed_form": "a", "frequency": 1}
    with pytest.raises(ValueError, match="duplicate"):
        coverage([row, row], [])
    with pytest.raises(ValueError, match="unknown"):
        coverage([row], [{"observed_form": "b", "status": "inferred"}])
