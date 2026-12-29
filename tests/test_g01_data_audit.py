import json
from pathlib import Path

from csango_llm.data.audit import ACTIONS, audit, digest

CONTRACTS = Path("contracts")


def fixture(root):
    allowed = {"collect", "store", "train", "evaluate"}
    registry = {"id": "rights", "schema_version": "1.0.0", "source_locator": "fixture",
                "rights": {a: {"value": "allowed" if a in allowed else "unknown",
                               "evidence": "fixture" if a in allowed else None,
                               "evidence_date": "2026-12-29" if a in allowed else None}
                           for a in ACTIONS}}
    (root / "registry.jsonl").write_text(json.dumps(registry) + "\n", encoding="utf-8")
    lineage, artifacts = [], []
    for split, hu, cs in (("train", "alma", "körte"), ("validation", "víz", "tó"),
                          ("test", "ég", "föld"), ("synthetic", "tél", "hó")):
        folder = root / split
        folder.mkdir()
        synthetic = split == "synthetic"
        actual = "train" if synthetic else split
        row = {"id": split + "-pair", "schema_version": "1.0.0", "source_id": "source",
               "source_locator": "fixture", "lineage": [actual + "-raw"],
               "rights_ref": "rights", "language": "hu", "dialect": None,
               "settlement": "Jugán", "provenance_type": "synthetic" if synthetic else "attested",
               "document_group": actual + "-doc", "speaker_group": actual + "-speaker",
               "quality_status": "accepted", "hu": hu, "cs_raw": cs, "cs_text": cs,
               "target_origin": "synthetic" if synthetic else "attested",
               "source_origin": "synthetic" if synthetic else "attested",
               "split": actual, "confidence": "high", "normalization_version": "fixture"}
        if synthetic:
            row.update(parent_ids=["train-pair"], generation_method="fixture",
                       generator_version="fixture-v1", modern_concept_ids=[])
        else:
            lineage.append({"id": split + "-raw", "kind": "raw", "split": split,
                            "source_id": "source", "rights_ref": "rights",
                            "version": "fixture", "parent_ids": []})
        pairs = folder / "pairs.jsonl"
        pairs.write_text(json.dumps(row) + "\n", encoding="utf-8")
        manifest = {"schema_version": "1.0.0", "dataset_version": "fixture",
                    "split_policy": "fixture", "lineage": [], "split": actual,
                    "files": [{"path": "pairs.jsonl", "sha256": digest(pairs), "count": 1}]}
        path = folder / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        artifacts.append({"kind": "synthetic" if synthetic else "authentic",
                          "manifest": split + "/manifest.json", "sha256": digest(path)})
    (root / "lineage.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in lineage), encoding="utf-8"
    )
    quarantine = root / "quarantine.json"
    quarantine.write_text("[]", encoding="utf-8")
    return {"registry": "registry.jsonl", "lineage": "lineage.jsonl", "artifacts": artifacts,
            "quarantine": "quarantine.json", "quarantine_sha256": digest(quarantine)}


def test_valid_fixture_aggregate_only(tmp_path):
    report = audit(fixture(tmp_path), tmp_path, CONTRACTS)
    assert report["status"] == "PASS"
    assert [a["count"] for a in report["artifacts"]] == [1, 1, 1, 1]
    assert report["artifacts"][0]["action_status"]["distribute_weights"] == "BLOCK"
    assert "alma" not in json.dumps(report)
    assert "train-pair" not in json.dumps(report)


def test_checksum_and_rights_block(tmp_path):
    spec = fixture(tmp_path)
    (tmp_path / "train/pairs.jsonl").write_text("changed", encoding="utf-8")
    assert audit(spec, tmp_path, CONTRACTS)["issues"]["file_checksum"] == 1
    registry = tmp_path / "registry.jsonl"
    data = json.loads(registry.read_text(encoding="utf-8"))
    data["rights"]["evaluate"]["value"] = "unknown"
    registry.write_text(json.dumps(data), encoding="utf-8")
    assert audit(spec, tmp_path, CONTRACTS)["issues"]["rights_evaluate"] == 2


def test_cross_split_parent_and_quarantine(tmp_path):
    spec = fixture(tmp_path)
    path = tmp_path / "lineage.jsonl"
    items = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    items[0]["parent_ids"] = ["validation-raw"]
    path.write_text("".join(json.dumps(x) + "\n" for x in items), encoding="utf-8")
    assert audit(spec, tmp_path, CONTRACTS)["issues"]["invalid_or_cross_split_lineage"] >= 1
    quarantine = tmp_path / "quarantine.json"
    quarantine.write_text('["train-raw"]', encoding="utf-8")
    spec["quarantine_sha256"] = digest(quarantine)
    assert audit(spec, tmp_path, CONTRACTS)["issues"]["quarantine_overlap"] >= 1


def test_exact_overlap(tmp_path):
    spec = fixture(tmp_path)
    path = tmp_path / "validation/pairs.jsonl"
    row = json.loads(path.read_text(encoding="utf-8"))
    row["hu"] = "ALMA"
    path.write_text(json.dumps(row), encoding="utf-8")
    manifest = tmp_path / "validation/manifest.json"
    doc = json.loads(manifest.read_text(encoding="utf-8"))
    doc["files"][0]["sha256"] = digest(path)
    manifest.write_text(json.dumps(doc), encoding="utf-8")
    spec["artifacts"][1]["sha256"] = digest(manifest)
    assert audit(spec, tmp_path, CONTRACTS)["issues"]["exact_overlap"] == 1
