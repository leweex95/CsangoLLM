"""Synthetic-only tests for C07 proposals and provenance."""

import json

import pytest

from contracts.validate import check
from csango_llm.linguistics.modern.candidates import canonical, generate
from csango_llm.linguistics.modern.romanian import build


def fixture():
    concepts = [
        {"schema_version": "1", "id": f"hu-computing-{i:03d}", "lemma": f"teszt{i}",
         "sense": f"próba leírás {i}", "pos": "noun", "domain": "computing", "priority": i,
         "context": "Önálló tesztmondat.", "lexicon_status": "unknown"}
        for i in (1, 2)
    ]
    first = concepts[0]
    cache = [{"concept_id": first["id"], "lemma": first["lemma"], "sense": first["sense"],
              "pos": "noun", "ro": "tesztro", "source_id": "hu-wiktionary",
              "locator": "https://hu.wiktionary.org/wiki/teszt1",
              "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
              "attribution": "Synthetic test attribution", "method": "manual_reference_lookup",
              "confidence": "low", "checked_on": "2026-01-01",
              "review_note": "Synthetic test only"}]
    refs, _ = build(concepts, cache)
    return concepts, refs


def test_proposals_are_not_attestations_and_preserve_evidence():
    concepts, refs = fixture()
    rows, evidence, audit = generate(concepts, refs)
    assert audit["proposed"] == 1 and audit["unknown"] == 1 and audit["attested"] == 0
    assert [r["status"] for r in rows] == ["proposed", "unknown"]
    assert all(not check("modern_lexicon", row) for row in rows)
    assert evidence[0]["romanian_reference"] == refs[0]["source"]
    assert {a["origin"] for a in evidence[0]["alternatives"]} == {
        "descriptive_paraphrase", "romanian_borrowing"
    }
    assert evidence[0]["confidence"] == "low" and evidence[0]["suffix_hypothesis"]
    assert rows[1]["forms"] == [] and evidence[1]["attestation"] == "none_available"
    assert canonical(rows) == canonical(generate(concepts[::-1], refs[::-1])[0])
    assert json.loads(canonical(rows)) == rows


def test_reject_stale_or_fabricated_reference():
    concepts, refs = fixture()
    refs[0]["lemma"] = "changed"
    with pytest.raises(ValueError, match="differ"):
        generate(concepts, refs)
    with pytest.raises(ValueError, match="exactly once"):
        generate(concepts, refs[:1])
    with pytest.raises(ValueError, match="limit"):
        generate(concepts, refs, limit=501)


def test_bounded_output():
    concepts, refs = fixture()
    rows, evidence, audit = generate(concepts, refs, limit=1)
    assert len(rows) == len(evidence) == audit["concepts"] == 1
