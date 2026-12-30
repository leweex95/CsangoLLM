import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from contracts.validate import check
from csango_llm.linguistics.lexicon import extract, extract_to_directory


def fixture() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    # Artificial contract examples, with no claimed real dialect evidence.
    base = {
        "schema_version": "1.0.0",
        "source_id": "MOCK_ONLY",
        "source_locator": "MOCK_ONLY",
        "lineage": [],
        "rights_ref": "mock-rights",
        "language": "mock",
        "dialect": "Northern Csángó",
        "settlement": "mock-village",
        "provenance_type": "attested",
        "document_group": "mock-doc",
        "speaker_group": None,
        "quality_status": "accepted",
    }
    pair = base | {
        "id": "pair-1",
        "lineage": ["raw-1"],
        "hu": "A ház nagy.",
        "cs_raw": "A ház nagy.",
        "cs_text": "A ház nagy.",
        "target_origin": "attested",
        "source_origin": "attested",
        "split": "train",
        "confidence": "high",
        "normalization_version": "mock-v1",
    }
    assignment = base | {
        "id": "raw-1",
        "group_id": "group-1",
        "split": "train",
        "dataset_version": "mock-v1",
    }
    right = {"value": "allowed", "evidence": "MOCK_ONLY", "evidence_date": "2026-01-01"}
    registry = {
        "id": "mock-rights",
        "schema_version": "1.0.0",
        "source_locator": "MOCK_ONLY",
        "rights": dict.fromkeys(
            ("collect", "store", "train", "evaluate", "external_process",
             "distribute_data", "distribute_derivatives", "distribute_weights"),
            right,
        ),
    }
    alignment = {
        "hu": "ház",
        "cs": "ház",
        "lemma": "ház",
        "gloss": "épület",
        "relation": "semantic",
        "review_ref": "mock-review",
        "confidence": "high",
        "status": "accepted",
    }
    return (
        {"kind": "corpus", "record": pair, "assignment_id": "raw-1", "alignment": alignment},
        {"raw-1": assignment},
        {"mock-rights": registry},
    )


def test_reviewed_train_and_contract() -> None:
    item, assignments, registry = fixture()
    entries, audit = extract([item], assignments, registry)
    assert len(entries) == 1
    assert check("attested_lexicon", entries[0]) == []
    assert entries[0]["evidence_ids"] == ["pair-1"]
    assert audit["entries"] == 1
    assert audit["unique_forms"] == 1
    assert audit["entries_audit"][entries[0]["id"]]["occurrences"] == 1
    assert extract([item], assignments, registry) == (entries, audit)


def test_held_out_and_partition_conflicts() -> None:
    item, assignments, registry = fixture()
    assignments["raw-1"]["split"] = "test"
    entries, audit = extract([item], assignments, registry)
    assert not entries
    assert audit["rejections"] == {"held_out": 1}
    assignments["raw-2"] = assignments["raw-1"] | {"id": "raw-2", "split": "train"}
    with pytest.raises(ValueError, match="partition"):
        extract([item], assignments, registry)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("source_origin", "synthetic", "not_train_attested"),
        ("quality_status", "uncertain", "unverified_attestation"),
        ("dialect", None, "unverified_attestation"),
        ("split", "validation", "not_train_attested"),
    ],
)
def test_reject_unverified_record(field: str, value: object, reason: str) -> None:
    item, assignments, registry = fixture()
    item["record"][field] = value
    entries, audit = extract([item], assignments, registry)
    assert not entries
    assert audit["rejections"] == {reason: 1}


def test_rights_and_alignment_gate() -> None:
    item, assignments, registry = fixture()
    registry["mock-rights"]["rights"]["train"] = {
        "value": "unknown", "evidence": None, "evidence_date": None
    }
    assert extract([item], assignments, registry)[1]["rejections"] == {"rights_unverified": 1}
    item, assignments, registry = fixture()
    item["alignment"]["cs"] = "invented"
    assert extract([item], assignments, registry)[1]["rejections"] == {"unaligned_form": 1}
    item["alignment"]["status"] = "unreviewed"
    assert extract([item], assignments, registry)[1]["rejections"] == {"unreviewed_alignment": 1}


def test_senses_and_deduplication() -> None:
    item, assignments, registry = fixture()
    other = deepcopy(item)
    other["alignment"]["gloss"] = "másik jelentés"
    entries, audit = extract([item, item, other], assignments, registry)
    assert len(entries) == 2
    assert audit["ambiguous_lemmas"] == 1
    assert audit["rejections"] == {"duplicate_evidence": 1}
    assert extract([other, item], assignments, registry)[0] == entries


def test_dictionary_requires_overlap_clearance() -> None:
    item, assignments, registry = fixture()
    record = {k: v for k, v in item["record"].items() if k not in {
        "hu", "cs_raw", "cs_text", "target_origin", "source_origin", "split",
        "confidence", "normalization_version",
    }}
    record |= {"raw_form": "ház", "gloss": "ház", "annotation": None}
    item = item | {"kind": "dictionary", "record": record}
    assert not extract([item], assignments, registry)[0]
    assert len(extract([item], assignments, registry, {"MOCK_ONLY": "mock-steward"})[0]) == 1


def test_local_export_hashes_and_no_overwrite(tmp_path: Path) -> None:
    item, assignments, registry = fixture()
    output = tmp_path / "research"
    manifest = extract_to_directory([item], assignments, registry, output)
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == digest
    entries = (output / "attested_lexicon.jsonl").read_text(encoding="utf-8").splitlines()
    assert check("attested_lexicon", json.loads(entries[0])) == []
    with pytest.raises(FileExistsError):
        extract_to_directory([item], assignments, registry, output)
