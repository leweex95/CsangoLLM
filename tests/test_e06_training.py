import json
from argparse import Namespace

import pytest
from csango_llm.training.data import check_isolation, encode, mix, read_release, sha256
from csango_llm.training.qlora import prepare


def pair(split):
    return {
        "id": split + "-1", "schema_version": "1.0.0", "source_id": "fixture",
        "source_locator": "self-authored", "lineage": [], "rights_ref": "fixture",
        "language": "hu", "dialect": "fixture", "settlement": None,
        "provenance_type": "attested", "document_group": split + "-doc",
        "speaker_group": split + "-speaker", "quality_status": "accepted",
        "hu": split + " source", "cs_raw": split + " target",
        "cs_text": split + " target", "target_origin": "attested",
        "source_origin": "attested", "split": split, "confidence": "high",
        "normalization_version": "fixture-v1",
    }


def release(root, split, rows):
    folder = root / split
    folder.mkdir()
    payload = "".join(json.dumps(r) + "\n" for r in rows).encode()
    (folder / "pairs.jsonl").write_bytes(payload)
    doc = {"schema_version": "1.0.0", "dataset_version": "fixture",
           "split_policy": "fixture", "lineage": [], "split": split,
           "files": [{"path": split + "/pairs.jsonl", "sha256": sha256(payload),
                      "count": len(rows)}]}
    manifest = root / (split + ".json")
    raw = json.dumps(doc).encode()
    manifest.write_bytes(raw)
    return manifest, sha256(raw)


def test_release_and_rights(tmp_path):
    train, th = release(tmp_path, "train", [pair("train")])
    val, vh = release(tmp_path, "validation", [pair("validation")])
    rights = tmp_path / "rights.json"
    args = Namespace(train=train, train_sha=th, validation=val, validation_sha=vh,
                     rights=rights, synthetic=None, synthetic_sha=None,
                     synthetic_fraction=0.0, seed=42)
    rights.write_text("{}")
    with pytest.raises(ValueError, match="authorization"):
        prepare(args)
    rights.write_text(json.dumps({
        "train": {"allowed": True, "evidence": "fixture", "manifest_sha256": th},
        "validation": {"allowed": True, "evidence": "fixture", "manifest_sha256": vh},
    }))
    train_rows, val_rows = prepare(args)
    assert len(train_rows) == len(val_rows) == 1
    (tmp_path / "train" / "pairs.jsonl").write_text("changed")
    with pytest.raises(ValueError, match="checksum"):
        read_release(train, th, "train")
    with pytest.raises(ValueError, match="only train"):
        read_release(val, vh, "test")


def test_isolation_and_mixing():
    train, val = pair("train"), pair("validation")
    val["document_group"] = train["document_group"]
    with pytest.raises(ValueError, match="document_group"):
        check_isolation([train], [val])
    assert mix([train], [], 0, 42) == [train]
    with pytest.raises(ValueError):
        mix([train], [], 0.5, 42)
    assert mix([train], [{"id": "synthetic"}], 0.5, 42) == mix(
        [train], [{"id": "synthetic"}], 0.5, 42
    )


class Tokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
        assert tokenize
        prefix = [1, 2, 3]
        return prefix if add_generation_prompt else prefix + [4, 5]


def test_target_mask_and_length():
    encoded = encode(pair("train"), Tokenizer(), 5)
    assert encoded["labels"] == [-100, -100, -100, 4, 5]
    with pytest.raises(ValueError, match="max_length"):
        encode(pair("train"), Tokenizer(), 4)
