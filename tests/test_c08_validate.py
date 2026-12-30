"""Synthetic-only tests for the C08 eligibility gate."""

import copy

import pytest

from csango_llm.linguistics.modern.candidates import generate
from csango_llm.linguistics.modern.romanian import build
from csango_llm.linguistics.modern.validate import fingerprint, screen


def fixture():
    concepts = [
        {"schema_version": "1", "id": f"hu-computing-{i:03d}", "lemma": f"teszt{i}",
         "sense": f"próba leírás {i}", "pos": "noun", "domain": "computing", "priority": i,
         "context": "Önálló tesztmondat.", "lexicon_status": "unknown"}
        for i in (1, 2)
    ]
    cache = [{"concept_id": concepts[0]["id"], "lemma": "teszt1", "sense": "próba leírás 1",
              "pos": "noun", "ro": "tesztro", "source_id": "hu-wiktionary",
              "locator": "https://hu.wiktionary.org/wiki/teszt1",
              "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
              "attribution": "Synthetic test attribution", "method": "manual_reference_lookup",
              "confidence": "low", "checked_on": "2026-01-01",
              "review_note": "Synthetic test only"}]
    refs, _ = build(concepts, cache)
    rows, provenance, _ = generate(concepts, refs)
    return concepts, refs, rows, provenance


def test_default_blocks_and_preserves_proposals():
    args = fixture()
    result = screen(*args)
    assert result["manifest"]["status"] == "blocked"
    assert result["manifest"]["reasons"] == {"plausibility_screen_required": 1, "unresolved": 1}
    assert result["manifest"]["eligible"] == 0
    assert len(result["sample_audit"]) == 2
    assert not result["accepted"]
    assert not result["manifest"]["training_clearance"]


def test_review_must_bind_exact_form_evidence_and_rights():
    args = fixture()
    row, side = args[2][0], args[3][0]
    review = {"concept_id": row["concept_id"], "digest": fingerprint(row, side),
              "form": row["forms"][0]["cs"], "reviewer_kind": "linguist",
              "decision": "plausible", "review_reference": "synthetic-review",
              "semantic_check": "aligned", "spelling_check": "checked",
              "reviewed_on": "2026-01-01", "synthetic_use": "allowed",
              "rights_reference": "synthetic-rights", "rights_date": "2026-01-01"}
    for field, value, reason in [
        ("digest", "stale", "review_mismatch"),
        ("form", "unlisted", "review_mismatch"),
        ("reviewer_kind", "unknown", "plausibility_screen_required"),
        ("reviewed_on", "invalid", "plausibility_screen_required"),
        ("semantic_check", "mismatch", "plausibility_screen_required"),
        ("spelling_check", "unchecked", "plausibility_screen_required"),
        ("synthetic_use", "unknown", "synthetic_rights_required"),
    ]:
        result = screen(*args, reviews=[{**review, field: value}])
        assert result["manifest"]["reasons"][reason] == 1
        assert not result["accepted"]
    result = screen(*args, reviews=[review])
    assert result["accepted"][0]["status"] == "proposed"
    assert len(result["accepted"][0]["forms"]) == 1
    assert result["provenance"][0]["gate_review"] == review
    assert not result["manifest"]["training_clearance"]
    automatic = {**review, "reviewer_kind": "assistant_screen"}
    result = screen(*args, reviews=[automatic])
    assert result["manifest"]["screening_modes"] == {"automatically_screened": 1}
    note = {"concept_id": row["concept_id"], "reviewer_kind": "assistant_screen",
            "assessment": "ambiguous", "note": "Synthetic ambiguity"}
    result = screen(*args, reviews=[automatic], sample_notes=[note])
    assert result["manifest"]["reasons"]["unresolved_screen_disagreement"] == 1


def test_tampering_and_duplicate_ids_fail_closed():
    args = fixture()
    altered = copy.deepcopy(args[2])
    altered[0]["forms"][0]["cs"] = "invented"
    result = screen(args[0], args[1], altered, args[3])
    assert result["manifest"]["reasons"]["c07_evidence_mismatch"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        screen(args[0], args[1], args[2] + [args[2][0]], args[3])
    with pytest.raises(ValueError, match="outside"):
        screen(*args, sample_notes=[{"concept_id": "not-in-sample"}])
