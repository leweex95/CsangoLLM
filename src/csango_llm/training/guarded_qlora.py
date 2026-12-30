"""Supported QLoRA entry point for reviewed, bracket-free model views.

Run with the same arguments as training.qlora. The historical runner remains
unchanged so its recorded E07 smoke evidence stays verifiable.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

from csango_llm.data.processing.normalize import model_text
from csango_llm.training import qlora

_load_splits = qlora.load_splits


def load_guarded_splits(manifest: Path, schema: Path, mode: str, config: qlora.Config
                        ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Validate the frozen splits first, then construct model-facing copies."""
    train, validation, info = _load_splits(manifest, schema, mode, config)

    def view(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{**row, "hu": model_text(row["hu"]), "cs_text": model_text(row["cs_text"])}
                for row in rows]

    return view(train), view(validation), {
        **info, "model_view_guard_sha256": qlora.sha256(Path(__file__)),
        "model_view_policy": "reject-unresolved-brackets-v1",
    }


def main() -> None:
    # Scope the guard to the existing runner's load step. The runner consumes
    # these exact validated copies, avoiding a separate preflight and reread.
    with patch.object(qlora, "load_splits", load_guarded_splits):
        qlora.main()


if __name__ == "__main__":
    main()
