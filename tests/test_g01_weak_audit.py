"""Synthetic tests for the sealed weak-release audit."""

import json
from pathlib import Path

import pytest

from csango_llm.data.weak_audit import audit_weak, digest, read_lines


def write_json(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj), encoding="utf-8")


def write_lines(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


@pytest.fixture
def fixture(tmp_path: Path) -> dict[str, Path]:
    release = tmp_path / "release"
    (release / "sealed-test").mkdir(parents=True)
    assignments = tmp_path / "assignments.jsonl"
    quarantine = tmp_path / "quarantine.json"
    registry = tmp_path / "registry.json"
    splits = ("train", "validation", "test")
    write_lines(assignments, [
        {"id": split, "split": split, "group_id": split, "document_group": split,
         "speaker_group": split, "rights_ref": "source"}
        for split in splits
    ])
    write_json(quarantine, {"assignment_sha256": digest(assignments), "excluded_ids": []})
    write_json(registry, {
        "id": "source",
        "rights": {
            action: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
            for action in ("collect", "store", "train", "evaluate")
        },
    })
    for split, hu, cs in (("train", "alpha", "beta"), ("validation", "gamma", "delta")):
        write_lines(release / (split + ".jsonl"), [{
            "id": split, "group_id": split, "split": split, "hu": hu, "cs_text": cs,
            "label_strength": "weak", "target_origin": "attested",
            "source_origin": "synthetic", "model_uncertain": split == "train",
        }])
    inputs = {"assignments": digest(assignments), "quarantine": digest(quarantine),
              "registry": digest(registry), "manifest": "a" * 64}
    hashes = {split: digest(release / (split + ".jsonl")) for split in splits[:2]}
    write_json(release / "manifest.json", {
        "kind": "private_weak_research", "version": "v1.1.0", "label_strength": "weak",
        "independent_validation": False, "test_payload_accessed": False,
        "input_sha256": inputs, "assignment_sha256": inputs["assignments"],
        "quarantine_sha256": inputs["quarantine"], "sha256": hashes,
        "counts": {"train": 1, "validation": 1, "test": 1},
        "prelabel_evidence": {"test": "b" * 64},
    })
    write_json(release / "sealed-test" / "manifest.json", {
        "kind": "sealed_private_test", "selection_allowed": False, "label_strength": "weak",
        "independent_validation": False, "count": 1, "sha256": "c" * 64,
        "input_sha256": inputs | {
            "prelabels": "d" * 64, "reference_manifest": digest(release / "manifest.json"),
            **{"reference_" + key: value for key, value in hashes.items()},
        },
    })
    return {"release": release, "assignments": assignments, "quarantine": quarantine,
            "registry": registry}


def run(fixture: dict[str, Path]) -> dict:
    release = fixture["release"]
    return audit_weak(
        release, fixture["assignments"], fixture["quarantine"], fixture["registry"],
        manifest_sha256=digest(release / "manifest.json"),
        sealed_manifest_sha256=digest(release / "sealed-test" / "manifest.json"),
    )


def test_valid_without_test_payload(fixture: dict) -> None:
    report = run(fixture)
    assert report["status"] == "PASS"
    assert report["counts"] == {"train": 1, "validation": 1}
    assert report["uncertain"] == {"train": 1, "validation": 0}
    assert report["test_payload_accessed"] is False
    assert report["test_payload_checksum_verified"] is False
    assert report["independent_validation"] is False
    assert report["rights"]["distribute_data"] == "BLOCK"
    assert not (fixture["release"] / "sealed-test" / "test.jsonl").exists()


def test_rejects_modified_split(fixture: dict) -> None:
    (fixture["release"] / "train.jsonl").write_text("{}", encoding="utf-8")
    assert run(fixture)["issues"]["split_checksum"] == 1


def test_rejects_cross_split_text(fixture: dict) -> None:
    import copy

    release = fixture["release"]
    row = json.loads((release / "validation.jsonl").read_text(encoding="utf-8"))
    row = copy.copy(row)
    row["hu"] = "ALPHA"
    write_lines(release / "validation.jsonl", [row])
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    manifest["sha256"]["validation"] = digest(release / "validation.jsonl")
    write_json(release / "manifest.json", manifest)
    sealed_path = release / "sealed-test" / "manifest.json"
    sealed = json.loads(sealed_path.read_text(encoding="utf-8"))
    sealed["input_sha256"]["reference_manifest"] = digest(release / "manifest.json")
    sealed["input_sha256"]["reference_validation"] = manifest["sha256"]["validation"]
    write_json(sealed_path, sealed)
    assert run(fixture)["issues"]["exact_overlap"] == 1


def test_rejects_unpinned_receipt(fixture: dict) -> None:
    with pytest.raises(ValueError, match="checksum"):
        audit_weak(fixture["release"], fixture["assignments"], fixture["quarantine"],
                   fixture["registry"], manifest_sha256="wrong", sealed_manifest_sha256="wrong")


def test_forbids_test_payload_even_when_requested(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="forbidden"):
        read_lines(tmp_path / "test.jsonl")

