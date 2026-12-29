import json
from pathlib import Path

import pytest

from csango_llm.training.build_notebook import ROOT, notebook
from csango_llm.training.qlora import Config, encode_pair, load_splits, make_fixture, sha256

SCHEMA = ROOT / "contracts/sentence_pair.schema.json"


def test_fixture_and_hashes(tmp_path):
    manifest = make_fixture(tmp_path)
    train, validation, info = load_splits(manifest, SCHEMA, "fixture", Config())
    assert len(train) == 4 and len(validation) == 2
    assert info["split_sha256"]["train"] == sha256(tmp_path / "train.jsonl")
    (tmp_path / "train.jsonl").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        load_splits(manifest, SCHEMA, "fixture", Config())


def test_leakage_and_test_paths_rejected(tmp_path):
    manifest = make_fixture(tmp_path)
    content = json.loads(manifest.read_text("utf-8"))
    valid = tmp_path / "validation.jsonl"
    rows = [json.loads(line) for line in valid.read_text("utf-8").splitlines()]
    rows[0]["document_group"] = "self-authored-train-0"
    valid.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    content["files"]["validation"]["sha256"] = sha256(valid)
    manifest.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(ValueError, match="leakage"):
        load_splits(manifest, SCHEMA, "fixture", Config())
    content["files"]["test"] = {"path": "test.jsonl", "sha256": "unused"}
    manifest.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(ValueError, match="Only train"):
        load_splits(manifest, SCHEMA, "fixture", Config())


def test_mode_and_revision_guards(tmp_path):
    manifest = make_fixture(tmp_path)
    with pytest.raises(ValueError, match="purpose"):
        load_splits(manifest, SCHEMA, "authentic", Config())
    with pytest.raises(ValueError, match="revision"):
        Config(revision="main").validate()
    with pytest.raises(ValueError, match="fraction"):
        Config(synthetic_fraction=1).validate()


class Tokenizer:
    def apply_chat_template(self, messages, add_generation_prompt, **kwargs):
        return [1, 2, 3] if add_generation_prompt else [1, 2, 3, 4, 5]


def test_target_mask_and_length():
    row = {"hu": "Szia", "cs_text": "Helló"}
    encoded = encode_pair(Tokenizer(), row, 5)
    assert encoded is not None
    assert encoded["labels"] == [-100, -100, -100, 4, 5]
    assert encode_pair(Tokenizer(), row, 4) is None


def test_notebook_matches_runner_and_schema():
    stored = json.loads((Path(ROOT) / "notebooks/qlora_kaggle.ipynb").read_text("utf-8"))
    assert stored == notebook()
