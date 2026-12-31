import hashlib
import json

import pytest

from csango_llm.augmentation.fixed_templates import extract_fixed, load_train, retrieve


def row(identifier, group, hu, cs):
    return {"id": identifier, "group_id": group, "split": "train", "hu": hu, "cs_text": cs,
            "source_origin": "synthetic", "target_origin": "attested",
            "label_strength": "weak", "review_basis": "owner_directed_bulk_status",
            "model_uncertain": False}


def test_fixed_contexts_preserve_lineage_and_reject_uncertainty():
    rows = [row("a", "g1", "alpha beta gamma", "delta epsilon zeta"),
            row("b", "g2", "alpha beta other", "delta epsilon other")]
    rows[1]["model_uncertain"] = True
    contexts, report = extract_fixed(rows)
    assert report["selected"] == 1
    assert report["rejected"] == {"model_uncertain": 1}
    assert contexts[0]["parent_ids"] == ["a"]
    assert contexts[0]["source_origin"] == "synthetic"
    assert contexts[0]["source_provenance"] == "model_proposed_hungarian"
    assert contexts[0]["target_origin"] == "attested"
    assert contexts[0]["slot_alignment"] == "unreviewed"


def test_retrieval_excludes_group_and_ranks_other_groups():
    rows = [row("a", "g1", "alpha beta gamma", "delta epsilon zeta"),
            row("b", "g2", "alpha beta other", "delta epsilon other"),
            row("c", "g3", "unrelated words here", "other words there")]
    contexts, _ = extract_fixed(rows)
    hits = retrieve(rows[0], contexts)
    assert [hit["source_id"] for hit in hits] == ["b"]
    assert hits[0]["retrieval_score"] > 0
    assert retrieve(rows[0], [c for c in contexts if c["group_id"] == "g1"]) == []


def test_rejects_nontraining_records_and_contexts():
    bad = row("a", "g1", "alpha beta gamma", "delta epsilon zeta") | {"split": "validation"}
    with pytest.raises(ValueError):
        extract_fixed([bad])
    with pytest.raises(ValueError):
        retrieve(bad, [])
    with pytest.raises(ValueError):
        retrieve(bad | {"split": "train"}, [{"split": "test", "group_id": "g2"}])


def test_load_train_checks_hash_without_opening_other_splits(tmp_path):
    data = b'{"split":"train"}'
    (tmp_path / "train.jsonl").write_bytes(data)
    manifest = {"version": "v1.1.0", "sha256": {"train": hashlib.sha256(data).hexdigest()},
                "counts": {"train": 1}}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    rows, _ = load_train(tmp_path)
    assert rows == [{"split": "train"}]
    (tmp_path / "train.jsonl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        load_train(tmp_path)

