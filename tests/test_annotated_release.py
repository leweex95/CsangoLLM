import hashlib
import json

import pytest

from csango_llm.data.releases.annotated import release_annotations
from csango_llm.data.releases.official import release_dataset


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def setup_release(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    private = tmp_path / "CsangoLLM/private-data"
    releases = private / "releases"
    releases.mkdir(parents=True)
    splits = ("train", "train", "validation", "test")
    rows = [{"id": f"id{i}", "split": s, "source": f"dialect source {i}"}
            for i, s in enumerate(splits)]
    entries = {r["id"]: {"status": "reviewed", "translation": f"translation {i}", "tags": []}
               for i, r in enumerate(rows)}
    assignments = [{"id": r["id"], "split": r["split"], "group_id": f"group{i}"}
                   for i, r in enumerate(rows)]
    assignment_path = private / "assignments.jsonl"
    assignment_path.write_text("".join(json.dumps(r) + "\n" for r in assignments), encoding="utf-8")
    quarantine = private / "quarantine.json"
    quarantine.write_text(json.dumps({"excluded_ids": [], "assignment_sha256":
                                      sha(assignment_path.read_bytes())}), encoding="utf-8")
    payload = {"schema_version": 1, "release_version": "v1.1.0", "lexicon": rows,
               "entries": entries, "counts": {"train": 2, "validation": 1, "test": 1}}
    release_dataset(payload, {r["id"]: r for r in assignments}, set(), releases)
    atlas_path = releases / "atlas-private-import-v1.json"
    atlas_path.write_text(json.dumps(payload | {"version": 2}), encoding="utf-8")
    config = {"snapshot": str(releases / "v1.1.0"), "releases": str(releases),
              "assignments": str(assignment_path), "quarantine": str(quarantine)}
    return config, releases, atlas_path


def test_release_inherits_opaque_heldout_and_excludes_train(setup_release):
    config, releases, atlas = setup_release
    data = json.loads(atlas.read_bytes())
    data["entries"]["id0"]["tags"] = ["romanian"]
    atlas.write_text(json.dumps(data), encoding="utf-8")
    base = releases / "v1.1.0"
    # An opaque sentinel verifies the release path never decodes test content.
    (base / "test.jsonl").write_bytes(b"opaque\xff")
    manifest = json.loads((base / "manifest.json").read_bytes())
    manifest["sha256"]["test"] = sha(b"opaque\xff")
    raw = json.dumps(manifest, sort_keys=True).encode()
    (base / "manifest.json").write_bytes(raw)
    receipt = json.loads((releases / "v1.1.0.receipt.json").read_bytes())
    receipt["sha256"] = sha(raw)
    (releases / "v1.1.0.receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    result = release_annotations(config, "v1.2.0")
    assert result["counts"] == {"train": 1, "validation": 1, "test": 1}
    assert (releases / "v1.2.0/test.jsonl").read_bytes() == b"opaque\xff"
    assert (releases / "v1.2.0/validation.jsonl").read_bytes() == (
        base / "validation.jsonl"
    ).read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        release_annotations(config, "v1.2.0")


def test_new_translation_requires_sealed_fingerprint_index(setup_release):
    config, releases, atlas = setup_release
    data = json.loads(atlas.read_bytes())
    data["entries"]["id0"]["translation"] = "new translation"
    atlas.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="sealed fingerprint"):
        release_annotations(config, "v1.2.0")
    assert not (releases / "v1.2.0").exists()


def test_modified_heldout_is_rejected(setup_release):
    config, releases, _ = setup_release
    (releases / "v1.1.0/test.jsonl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        release_annotations(config, "v1.2.0")
