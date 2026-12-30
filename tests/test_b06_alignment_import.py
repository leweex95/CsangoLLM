"""Synthetic tests for checksum bound B06 alignment import."""

import hashlib
import json

import pytest

from csango_llm.linguistics.lexicon.alignment_import import import_alignments, record_hash


def fixture():
    base = {"schema_version": "1.0.0", "source_id": "MOCK_ONLY", "source_locator": "MOCK_ONLY",
            "lineage": [], "rights_ref": "mock-rights", "language": "mock",
            "dialect": "Northern Csángó", "settlement": "mock-village",
            "provenance_type": "attested", "document_group": "mock-doc",
            "speaker_group": None, "quality_status": "accepted"}
    pair = base | {"id": "pair-1", "lineage": ["raw-1"], "hu": "A ház nagy.",
                   "cs_raw": "A ház nagy.", "cs_text": "A ház nagy.",
                   "target_origin": "attested", "source_origin": "attested",
                   "split": "train", "confidence": "high", "normalization_version": "mock-v1"}
    assignment = base | {"id": "raw-1", "group_id": "group-1", "split": "train",
                         "dataset_version": "mock-v1"}
    right = {"value": "allowed", "evidence": "MOCK_ONLY", "evidence_date": "2026-01-01"}
    registry = {"mock-rights": {
        "id": "mock-rights", "schema_version": "1.0.0", "source_locator": "MOCK_ONLY",
        "rights": dict.fromkeys(("collect", "store", "train", "evaluate", "external_process",
                                 "distribute_data", "distribute_derivatives",
                                 "distribute_weights"), right)}}
    alignment = {"hu": "ház", "cs": "ház", "lemma": "ház", "gloss": "épület",
                 "relation": "semantic", "review_ref": "mock-review", "confidence": "high",
                 "status": "accepted"}
    raw = (json.dumps(pair, ensure_ascii=False) + chr(10)).encode()
    review = {"records_sha256": hashlib.sha256(raw).hexdigest(), "review_type": "owner_local",
              "independently_validated": False, "entries": [
                  {"record_id": "pair-1", "record_sha256": record_hash(pair),
                   "assignment_id": "raw-1", "status": "accepted", "alignment": alignment}]}
    return raw, review, {"raw-1": assignment}, registry


def run_import(raw, review, assignments, registry):
    data = json.dumps(review, ensure_ascii=False).encode()
    return import_alignments(raw, data, records_sha256=hashlib.sha256(raw).hexdigest(),
                             reviews_sha256=hashlib.sha256(data).hexdigest(),
                             assignments=assignments, registries=registry)


def test_import_verified_alignment():
    items, report = run_import(*fixture())
    assert len(items) == 1
    assert report["imported"] == 1
    assert report["independently_validated"] is False


def test_reject_stale_record_and_false_independence():
    raw, review, assignments, registry = fixture()
    review["entries"][0]["record_sha256"] = "wrong"
    with pytest.raises(ValueError, match="binding"):
        run_import(raw, review, assignments, registry)
    raw, review, assignments, registry = fixture()
    review["independently_validated"] = True
    with pytest.raises(ValueError, match="independence"):
        run_import(raw, review, assignments, registry)


def test_heldout_and_unaligned_excluded():
    raw, review, assignments, registry = fixture()
    assignments["raw-1"]["split"] = "test"
    items, report = run_import(raw, review, assignments, registry)
    assert not items
    assert report["skipped"]["held_out"] == 1
    raw, review, assignments, registry = fixture()
    review["entries"][0]["alignment"]["cs"] = "MOCK_MISSING"
    items, report = run_import(raw, review, assignments, registry)
    assert not items
    assert report["skipped"]["unaligned_form"] == 1
