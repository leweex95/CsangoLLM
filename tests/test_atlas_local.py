import json

import pytest

from csango_llm.deployment import atlas_local


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    folder = tmp_path / "CsangoLLM/private-data/corpus"
    snapshot = folder / "snapshot"
    snapshot.mkdir(parents=True)
    (snapshot / "train.jsonl").write_text(
        json.dumps({"id": "train", "split": "train", "group_id": "g1"}) + "\n", encoding="utf-8"
    )
    assignments = folder / "assignments.jsonl"
    assignments.write_text(
        "\n".join(
            json.dumps(r)
            for r in [
                {"id": "a", "split": "train", "group_id": "g1"},
                {"id": "b", "split": "test", "group_id": "g2"},
            ]
        ),
        encoding="utf-8",
    )
    atlas = {
        "version": 1,
        "lexicon": [{"id": "train", "source": "fixture"}, {"id": "test", "source": "held-out"}],
        "entries": {
            ident: {"revision": 0, "status": "reviewed", "tags": [], "translation": "fixture"}
            for ident in ("train", "test")
        },
        "history": [],
    }
    (folder / "atlas-private-import-v1.json").write_text(json.dumps(atlas), encoding="utf-8")
    return {"snapshot": str(snapshot), "assignments": str(assignments)}


def test_private_queue_and_revision(config):
    view = atlas_local.view(config)
    assert [r["id"] for r in view["lexicon"]] == ["train"]
    change = {
        "id": "train",
        "revision": 0,
        "status": "reviewed",
        "tags": ["romanian"],
        "translation": "updated",
    }
    assert atlas_local.save(config, [change])["version"] == 2
    assert atlas_local.view(config)["entries"]["train"]["tags"] == ["romanian"]
    with pytest.raises(ValueError, match="conflict"):
        atlas_local.save(config, [change])
    with pytest.raises(ValueError, match="unknown"):
        atlas_local.save(config, [{**change, "id": "test"}])


def test_word_count_excludes_editorial_markup():
    assert atlas_local.words("Egy [editor] szó | itt.") == 3
