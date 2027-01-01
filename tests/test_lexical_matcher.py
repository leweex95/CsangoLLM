import json
from typing import Any

import pytest

from csango_llm.deployment import lexical_matcher


def test_private_matcher_storage(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    folder = tmp_path / "CsangoLLM/private-data/moma-20261229"
    folder.mkdir(parents=True)
    snapshot = {"entries": [{"id": "a", "variants": [{"form": "one"}]}]}
    (folder / "lexical-atlas-research-v1.json").write_text(json.dumps(snapshot))
    board: dict[str, Any] = {"version": 1, "next": 1, "rejected": [],
             "groups": [{"id": "g:a", "members": ["a::one"], "canonical": "a::one",
                         "approved": True}]}
    assert lexical_matcher.view({})["board"] is None
    lexical_matcher.save({}, board)
    assert lexical_matcher.view({})["board"] == board
    board["groups"][0]["members"].append("unknown")
    with pytest.raises(ValueError):
        lexical_matcher.save({}, board)
    with pytest.raises(ValueError):
        lexical_matcher.paths({"lexical_atlas_snapshot": str(tmp_path / "outside.json")})
