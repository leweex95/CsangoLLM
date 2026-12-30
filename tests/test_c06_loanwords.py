"""Synthetic tests for the loanword evidence audit."""

from typing import Any

import pytest

from csango_llm.linguistics.modern.loanwords import audit, write_bundle


def fixture() -> tuple[Any, Any, Any, Any]:
    record = {
        "id": "lex-mock", "schema_version": "1.0.0", "source_id": "MOCK_ONLY",
        "source_locator": "MOCK_ONLY", "lineage": ["raw-mock"], "rights_ref": "mock-rights",
        "language": "mock", "dialect": "Northern Csángó", "settlement": "mock-village",
        "provenance_type": "attested", "document_group": "mock-doc", "speaker_group": None,
        "quality_status": "accepted", "forms": [{"hu": "MOCK_HU", "cs": "MOCK_CS"}],
        "lemma": "MOCK_CS", "gloss": "MOCK_SENSE", "evidence_ids": ["pair-mock"],
    }
    rights = {"value": "allowed", "evidence": "MOCK_ONLY", "evidence_date": "2026-01-01"}
    registry = {"mock-rights": {
        "id": "mock-rights", "schema_version": "1.0.0", "source_locator": "MOCK_ONLY",
        "rights": dict.fromkeys(("collect", "store", "train", "evaluate", "external_process",
                                 "distribute_data", "distribute_derivatives",
                                 "distribute_weights"), rights),
    }}
    claim = {"record_id": "lex-mock", "kind": "corpus", "classification": "loanword",
             "form": "MOCK_CS", "romanian": "MOCK_RO", "sense": "MOCK_SENSE",
             "citation": "MOCK_CITATION", "review_ref": "MOCK_REVIEW",
             "confidence": "high", "adaptation": "unknown", "note": "MOCK_NOTE"}
    assignments = [{"id": "pair-mock", "split": "train", "group_id": "mock-group"}]
    return record, claim, registry, assignments


def test_reviewed_evidence_and_bundle(tmp_path):
    record, claim, registry, assignments = fixture()
    rows, report = audit([record], [claim], assignments=assignments, ancestry={}, registry=registry)
    assert len(rows) == 1
    assert rows[0]["form"] == "MOCK_CS"
    assert report["adaptation"] == {"unknown": 1}
    write_bundle(tmp_path / "out", rows, report)
    assert (tmp_path / "out/loanword_evidence.jsonl").exists()


@pytest.mark.parametrize("classification", ["likely_loanword", "code_switch", "uncertain",
                                             "lookalike"])
def test_uncertain_classes_remain_excluded(classification):
    record, claim, registry, assignments = fixture()
    claim["classification"] = classification
    rows, report = audit([record], [claim], assignments=assignments, ancestry={}, registry=registry)
    assert not rows
    assert report["classifications"][classification] == 1


def test_heldout_and_rights_fail_closed():
    record, claim, registry, assignments = fixture()
    assignments[0]["split"] = "test"
    with pytest.raises(PermissionError):
        audit([record], [claim], assignments=assignments, ancestry={}, registry=registry)
    assignments[0]["split"] = "train"
    registry["mock-rights"]["rights"]["train"]["value"] = "unknown"
    with pytest.raises(PermissionError):
        audit([record], [claim], assignments=assignments, ancestry={}, registry=registry)


def test_dictionary_requires_clearance_and_exact_form():
    record, claim, registry, assignments = fixture()
    claim["kind"] = "dictionary"
    with pytest.raises(PermissionError):
        audit([record], [claim], assignments=assignments, ancestry={}, registry=registry)
    claim["form"] = "OTHER"
    with pytest.raises(ValueError, match="form"):
        audit([record], [claim], assignments=assignments, ancestry={}, registry=registry,
              dictionary_clearances={"MOCK_ONLY": "mock-clearance"})
