"""Synthetic tests for the private provisional B08 audit."""

import json

import pytest

from csango_llm.data.processing.owner_pairs import assemble
from csango_llm.data.processing.review_import import import_reviews
from csango_llm.data.release.authentic import audit, sha, source_hash


def encode(value):
    return json.dumps(value, ensure_ascii=False).encode()


def fixture():
    base = {
        "candidate_id": "candidate", "record_id": "record", "group_id": "group",
        "split": "train", "settlement": "fixture-village", "source_id": "fixture",
        "source_locator": "https://example.test/record", "rights_ref": "fixture",
        "lineage": ["parent"], "cs_raw": "MOCK raw", "cs_text": "MOCK text",
        "target_origin": "attested", "source_origin": "synthetic", "method": "fixture",
    }
    draft = base | {"status": "machine_reviewed", "draft": {"hu": "Synthetic."}}
    drafts = encode(draft) + b"\n"
    mapped = {
        "drafts_sha256": sha(drafts), "reviewer_code": "owner", "review_type": "owner_chat",
        "independent_validation": False,
        "mapping": "viewer_filtered_file_order_verified_by_accepted_text",
        "entries": [{"candidate_id": "candidate", "ordinal": 1, "decision": "accepted",
                     "hungarian": "Synthetic."}],
    }
    reviews = encode(import_reviews(drafts, mapped, sha(drafts)))
    pairs, _ = assemble(drafts, reviews, sha(drafts), sha(reviews))
    candidate = base | {"id": "candidate", "provenance_type": "attested",
                        "flags": [], "language": "fixture", "dialect": "Northern Csángó",
                        "quality_status": "accepted"}
    assignment = {"id": "record", "group_id": "group", "split": "train",
                  "source_id": "fixture", "source_locator": base["source_locator"],
                  "rights_ref": "fixture", "document_group": None, "speaker_group": None}
    right = {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
    registry = {"id": "fixture", "schema_version": "1.0.0",
                "source_locator": "https://example.test/registry",
                "rights": dict.fromkeys(("collect", "store", "train", "evaluate",
                                         "external_process", "distribute_data",
                                         "distribute_derivatives", "distribute_weights"), right)}
    candidates = encode(candidate) + b"\n"
    assignments = encode(assignment) + b"\n"
    inputs = {
        "pairs": encode(pairs[0]) + b"\n", "drafts": drafts, "reviews": reviews,
        "candidates": candidates, "assignments": assignments, "registry": encode(registry),
        "manifest": encode({"mode": "research", "sha256": {
            "train/candidates.jsonl": sha(candidates),
        }}),
        "quarantine": encode({"assignment_sha256": sha(assignments), "excluded_ids": ["other"]}),
    }
    return inputs, {k: sha(v) for k, v in inputs.items()}, candidate


def test_private_research_only_and_exact_provenance():
    inputs, pins, _ = fixture()
    rows, report = audit(inputs, pins)
    assert len(rows) == 1
    assert rows[0]["source_origin"] == "synthetic"
    assert not report["authentic_release"]
    assert report["counts"] == {"train": 1, "validation": 0, "test": 0}
    with pytest.raises(ValueError, match="checksum"):
        audit(inputs | {"pairs": b"changed"}, pins)


def test_missing_source_quality_requires_hash_bound_review():
    inputs, pins, candidate = fixture()
    candidate |= {"flags": ["uncertain"], "language": None, "dialect": None}
    inputs["candidates"] = encode(candidate) + b"\n"
    pins["candidates"] = sha(inputs["candidates"])
    inputs["manifest"] = encode({"mode": "research", "sha256": {
        "train/candidates.jsonl": pins["candidates"],
    }})
    pins["manifest"] = sha(inputs["manifest"])
    rows, report = audit(inputs, pins)
    assert not rows
    assert report["excluded"] == {"source_quality_unresolved": 1}
    review = {"status": "accepted", "review_ref": "fixture-review",
              "source_sha256": source_hash(candidate), "language": "Hungarian",
              "dialect": "Northern Csángó", "review_type": "owner_local",
              "independently_validated": False,
              "checks": dict.fromkeys(("language", "dialect", "role", "boundary"), True)}
    rows, _ = audit(inputs, pins, source_reviews={"candidate": review})
    assert len(rows) == 1
    rows, _ = audit(inputs, pins, source_reviews={"candidate": review | {"source_sha256": "bad"}})
    assert not rows
    rows, _ = audit(inputs, pins, source_reviews={"candidate": review | {"checks": {}}})
    assert not rows
    rows, _ = audit(inputs, pins, source_reviews={
        "candidate": review | {"independently_validated": True},
    })
    assert not rows
    linguist = review | {"review_type": "linguist", "qualification_ref": "fixture-qualification",
                         "independently_validated": True,
                         "independence_ref": "fixture-independence"}
    rows, _ = audit(inputs, pins, source_reviews={"candidate": linguist})
    assert len(rows) == 1
    assert rows[0]["independently_validated"] is False
    rows, _ = audit(inputs, pins, source_reviews={
        "candidate": linguist | {"qualification_ref": ""},
    })
    assert not rows
    rows, _ = audit(inputs, pins, source_reviews={
        "candidate": linguist | {"independence_ref": ""},
    })
    assert not rows


def test_quarantine_and_cross_split_group():
    inputs, pins, _ = fixture()
    inputs["quarantine"] = encode({"assignment_sha256": pins["assignments"],
                                  "excluded_ids": ["parent"]})
    pins["quarantine"] = sha(inputs["quarantine"])
    rows, report = audit(inputs, pins)
    assert not rows
    assert report["excluded"] == {"quarantined": 1}
    inputs["assignments"] += encode({"id": "other", "group_id": "group", "split": "test"}) + b"\n"
    pins["assignments"] = sha(inputs["assignments"])
    inputs["quarantine"] = encode({"assignment_sha256": pins["assignments"],
                                  "excluded_ids": ["parent"]})
    pins["quarantine"] = sha(inputs["quarantine"])
    with pytest.raises(ValueError, match="cross-split"):
        audit(inputs, pins)


def test_training_rights_must_have_evidence():
    inputs, pins, _ = fixture()
    registry = json.loads(inputs["registry"])
    registry["rights"]["train"]["value"] = "unknown"
    inputs["registry"] = encode(registry)
    pins["registry"] = sha(inputs["registry"])
    rows, report = audit(inputs, pins)
    assert not rows
    assert report["excluded"] == {"rights_unverified": 1}
