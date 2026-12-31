import hashlib
import json

import pytest

from csango_llm.selection.rescore_saved import rescore


def fixture(tmp_path):
    snapshot = tmp_path / "snapshot"
    upload = tmp_path / "upload"
    run = tmp_path / "run"
    for folder in (snapshot, upload, run / "adapter"):
        folder.mkdir(parents=True)

    def write(path, data):
        path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def encoded(obj):
        return json.dumps(obj).encode()

    train = [{"id": "t", "group_id": "t", "split": "train", "label_strength": "weak",
              "hu": "train", "cs_text": "train target"}]
    val = [{"id": "v", "group_id": "v", "split": "validation", "label_strength": "weak",
            "hu": "source", "cs_text": "target"}]
    hashes = {}
    for split, rows in (("train", train), ("validation", val)):
        hashes[split] = write(snapshot / (split + ".jsonl"), encoded(rows[0]) + b"\n")
        write(upload / (split + ".jsonl"),
              encoded({k: rows[0][k] for k in ("hu", "cs_text")}) + b"\n")
    write(snapshot / "manifest.json", encoded({
        "kind": "private_weak_research", "version": "fixture",
        "sha256": hashes, "counts": {"train": 1, "validation": 1},
    }))
    inventory = {name: write(run / "adapter" / name, name.encode())
                 for name in ("adapter_config.json", "adapter_model.safetensors")}
    saved = {
        "model": "fixture", "revision": "fixture-revision",
        "train_sha256": hashlib.sha256((upload / "train.jsonl").read_bytes()).hexdigest(),
        "validation_sha256": hashlib.sha256((upload / "validation.jsonl").read_bytes()).hexdigest(),
        "report_sha256": write(run / "report.json", b"{}"),
        "adapter_files": inventory,
        "records": [{"output": "target", "failed": False}],
        "baseline_records": None,
    }
    write(run / "selection.json", encoded(saved))
    return snapshot, upload, run


def test_missing_matched_base_stays_missing(tmp_path):
    snapshot, upload, run = fixture(tmp_path)
    result = rescore(snapshot, upload, {"candidate": run})
    assert result["groups"] == 1
    assert result["models"]["candidate"]["mean_sentence_chrf"] == pytest.approx(100)
    assert result["models"]["candidate"]["matched_delta"] is None


def test_tampered_adapter_rejected(tmp_path):
    snapshot, upload, run = fixture(tmp_path)
    (run / "adapter/adapter_config.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="adapter checksum"):
        rescore(snapshot, upload, {"candidate": run})


def test_reordered_or_changed_upload_rejected(tmp_path):
    snapshot, upload, run = fixture(tmp_path)
    (upload / "validation.jsonl").write_bytes(b'{"hu":"changed","cs_text":"target"}\n')
    with pytest.raises(ValueError, match="uploaded validation"):
        rescore(snapshot, upload, {"candidate": run})
