"""Synthetic tests for owner-directed private prelabel imports."""

import json

import pytest

from csango_llm.data.processing.v1_research import sha
from csango_llm.deployment.prelabels_local import prepare_prelabels, seal_test


def fixture(split="validation"):
    candidate = {
        "id": "c1", "record_id": "r1", "group_id": "g1", "split": split,
        "document_group": "d1", "speaker_group": "s1", "source_id": "moma",
        "source_locator": "fixture:1", "rights_ref": "moma", "lineage": [],
        "cs_text": "target [editorial].",
    }
    assignment = {k: candidate[k] for k in (
        "group_id", "split", "document_group", "speaker_group", "source_id",
        "source_locator", "rights_ref",
    )} | {"id": "r1"}
    label = {
        "id": "c1", "record_id": "r1", "group_id": "g1", "split": split,
        "source": "target.", "translation": "translation.", "uncertain": True,
        "status": "pending", "tags": [],
    }
    registry = {"id": "moma", "rights": {
        k: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
        for k in ("store", "train", "evaluate")
    }}
    quarantine = {"excluded_ids": ["other"], "assignment_sha256": ""}
    return [label], [candidate], [assignment], quarantine, registry


def test_auto_accept_preserves_weak_uncertainty_and_split():
    labels, candidates, assignments, quarantine, registry = fixture()
    labels[0]["tags"] = ["auto_labeled"]
    rows, report = prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                                     split="validation", owner_authorized=True)
    assert report["count"] == 1
    assert rows[0]["split"] == "validation"
    assert rows[0]["model_uncertain"] is True
    assert rows[0]["label_strength"] == "weak"
    assert rows[0]["independently_validated"] is False
    assert rows[0]["review_basis"] == "owner_directed_auto_accept"
    assert labels[0]["status"] == "pending"


def test_exclusions_and_authorization():
    labels, candidates, assignments, quarantine, registry = fixture()
    def prepare():
        return prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                                 split="validation", owner_authorized=True)
    labels[0]["tags"] = ["romanian"]
    assert prepare()[1]["excluded"]["excluded_qc"] == 1
    labels[0]["tags"] = []
    labels[0]["translation"] = ""
    assert prepare()[0] == []
    labels[0]["translation"] = "translation."
    quarantine["excluded_ids"] = ["r1"]
    assert prepare()[1]["excluded"]["quarantined"] == 1
    with pytest.raises(ValueError):
        prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                          split="validation", owner_authorized=False)


def test_split_source_and_rights_guards():
    labels, candidates, assignments, quarantine, registry = fixture()
    with pytest.raises(ValueError):
        prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                          split="test", owner_authorized=True)
    labels[0]["record_id"] = "wrong"
    with pytest.raises(ValueError):
        prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                          split="validation", owner_authorized=True)
    labels[0]["record_id"] = "r1"
    labels[0]["source"] = "wrong"
    rows, _ = prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                                split="validation", owner_authorized=True)
    assert not rows
    registry["rights"]["evaluate"]["value"] = "unknown"
    with pytest.raises(ValueError):
        prepare_prelabels(labels, candidates, assignments, quarantine, registry,
                          split="validation", owner_authorized=True)


def test_seal_test_returns_only_receipt_and_rejects_overlap(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    root = tmp_path / "CsangoLLM" / "private-data"
    root.mkdir(parents=True)
    labels, candidates, assignments, quarantine, registry = fixture("test")
    def packed(value):
        return json.dumps(value).encode()
    def jsonl(value):
        return b"".join(packed(row) + b"\n" for row in value)
    assignment_data = jsonl(assignments)
    quarantine["assignment_sha256"] = sha(assignment_data)
    candidate_data = jsonl(candidates)
    manifest = {"mode": "research", "sha256": {"test/candidates.jsonl": sha(candidate_data)}}
    train_data, val_data = jsonl([{"id": "other", "group_id": "other", "split": "train",
                                  "hu": "different", "cs_text": "different"}]), b""
    reference = {"assignment_sha256": sha(assignment_data),
                 "quarantine_sha256": sha(packed(quarantine)),
                 "sha256": {"train": sha(train_data), "validation": sha(val_data)}}
    data = {"prelabels": jsonl(labels), "candidates": candidate_data,
            "assignments": assignment_data, "quarantine": packed(quarantine),
            "registry": packed(registry), "manifest": packed(manifest),
            "reference_manifest": packed(reference), "reference_train": train_data,
            "reference_validation": val_data}
    paths = {k: root / k for k in data}
    for k, v in data.items():
        paths[k].write_bytes(v)
    pins = {"manifest_sha256": sha(data["manifest"]),
            "quarantine_sha256": sha(data["quarantine"]),
            "prelabels_sha256": sha(data["prelabels"]),
            "reference_manifest_sha256": sha(data["reference_manifest"]),
            "owner_authorized": True}
    receipt = seal_test(paths, root / "sealed", **pins)
    assert receipt["count"] == 1 and not receipt["selection_allowed"]
    assert "translation." not in json.dumps(receipt)
    assert (root / "sealed" / "test.jsonl").exists()
    data["reference_train"] = jsonl([{"id": "other", "group_id": "other", "split": "train",
                                     "hu": "translation.", "cs_text": "different"}])
    reference["sha256"]["train"] = sha(data["reference_train"])
    data["reference_manifest"] = packed(reference)
    paths["reference_train"].write_bytes(data["reference_train"])
    paths["reference_manifest"].write_bytes(data["reference_manifest"])
    pins["reference_manifest_sha256"] = sha(data["reference_manifest"])
    with pytest.raises(ValueError, match="overlaps"):
        seal_test(paths, root / "overlap", **pins)
    assert not (root / "overlap").exists()
