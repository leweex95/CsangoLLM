"""Load paired H01 snapshots for private exploratory QLoRA."""

import json
from pathlib import Path

from csango_llm.data.processing.v1_research import clean, jsonl, sha


def load(manifest: Path) -> tuple[list[dict], list[dict], dict]:
    raw = manifest.read_bytes()
    receipt = json.loads(raw)
    if receipt.get("kind") != "private_weak_research" or receipt.get("test_payload_accessed"):
        raise ValueError("private research snapshot required")
    splits = {}
    seen = {"id": set(), "group": set(), "text": set()}
    for split in ("train", "validation"):
        data = (manifest.parent / (split + ".jsonl")).read_bytes()
        if sha(data) != receipt["sha256"][split]:
            raise ValueError("snapshot checksum differs")
        rows = jsonl(data)
        if (split == "train" and not rows) or len(rows) != receipt["counts"][split]:
            raise ValueError("invalid paired split count")
        if any(r.get("split") != split or r.get("label_strength") != "weak" for r in rows):
            raise ValueError("invalid research split")
        current = {
            "id": {r["id"] for r in rows},
            "group": {r["group_id"] for r in rows},
            "text": {clean(r[k]).casefold() for r in rows for k in ("hu", "cs_text")},
        }
        if len(current["id"]) != len(rows) or any(seen[k] & current[k] for k in seen):
            raise ValueError("cross-split or duplicate research records")
        for key in seen:
            seen[key].update(current[key])
        splits[split] = rows
    return (
        splits["train"],
        splits["validation"],
        {
            "manifest_sha256": sha(raw),
            "split_sha256": receipt["sha256"],
            "train_count": len(splits["train"]),
            "validation_count": len(splits["validation"]),
            "purpose": "private_weak_research",
            "version": receipt["version"],
        },
    )
