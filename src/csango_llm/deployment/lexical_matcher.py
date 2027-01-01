"""Private lexical matcher storage for the paired research console."""
import json
import os
import threading
from pathlib import Path

from csango_llm.data.atlas_board import validate
from csango_llm.deployment.local import atomic

LOCK = threading.Lock()


def paths(config):
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    snapshot = Path(config.get("lexical_atlas_snapshot") or
                    root / "moma-20261229/lexical-atlas-research-v1.json").resolve()
    if not snapshot.is_relative_to(root):
        raise ValueError("Private snapshot required")
    return snapshot, snapshot.with_name(snapshot.stem + "-board.json")


def view(config):
    snapshot, board = paths(config)
    with LOCK:
        data = json.loads(snapshot.read_text(encoding="utf-8-sig"))
        saved = json.loads(board.read_text(encoding="utf-8")) if board.exists() else None
        if saved is not None:
            validate(saved, data)
        return {"snapshot": data, "board": saved}


def save(config, state):
    snapshot, board = paths(config)
    with LOCK:
        data = json.loads(snapshot.read_text(encoding="utf-8-sig"))
        validate(state, data)
        atomic(board, state)
    return {"saved": True}
