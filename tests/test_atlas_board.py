from typing import Any

import pytest

from csango_llm.data.atlas_board import validate


def test_board_rejects_unknown_and_duplicate_cards():
    snapshot = {"entries": [{"id": "a", "variants": [{"form": "one"}, {"form": "two"}]}]}
    board: dict[str, Any] = {"version": 1, "next": 1, "rejected": [],
             "groups": [{"id": "g:a", "members": ["a::one", "a::two"],
                         "canonical": "a::one", "approved": False}]}
    validate(board, snapshot)
    board["groups"][0]["members"].append("a::one")
    with pytest.raises(ValueError):
        validate(board, snapshot)
