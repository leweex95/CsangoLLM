"""Read only authorized train/validation releases and format target-masked chats."""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

from contracts.validate import check


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_release(manifest: Path, expected_hash: str, split: str, *, synthetic: bool = False
                 ) -> list[dict[str, Any]]:
    if split not in ("train", "validation"):
        raise ValueError("training accepts only train and validation")
    raw = manifest.read_bytes()
    if sha256(raw) != expected_hash:
        raise ValueError("manifest checksum mismatch")
    doc = json.loads(raw)
    if check("benchmark_manifest", doc) or doc["split"] != split or not doc["files"]:
        raise ValueError("invalid or wrong-split manifest")
    root = manifest.parent.resolve()
    rows = []
    seen = set()
    for item in doc["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts or split not in relative.parts:
            raise ValueError("file must be relative and inside the requested split")
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError("file escapes release root")
        payload = path.read_bytes()
        if sha256(payload) != item["sha256"]:
            raise ValueError("data checksum mismatch")
        lines = payload.decode("utf-8").splitlines()
        if len(lines) != item["count"]:
            raise ValueError("record count mismatch")
        for line in lines:
            row = json.loads(line)
            kind = "synthetic_pair" if synthetic else "sentence_pair"
            if check(kind, row):
                raise ValueError("invalid pair schema")
            if row["split"] != split or row["quality_status"] != "accepted":
                raise ValueError("unapproved or wrong-split pair")
            if synthetic:
                if (
                    split != "train" or row["provenance_type"] != "synthetic"
                    or not row["parent_ids"]
                ):
                    raise ValueError("synthetic training requires parent lineage")
            elif row["provenance_type"] != "attested" or row["target_origin"] != "attested":
                raise ValueError("authentic target required")
            if row["id"] in seen:
                raise ValueError("duplicate pair ID")
            seen.add(row["id"])
            rows.append(row)
    if not rows:
        raise ValueError("empty release")
    return rows


def check_isolation(train: list[dict[str, Any]], validation: list[dict[str, Any]]) -> None:
    for field in ("id", "document_group", "speaker_group"):
        left = {r[field] for r in train if r[field] is not None}
        right = {r[field] for r in validation if r[field] is not None}
        if left & right:
            raise ValueError(f"train/validation overlap: {field}")
    if {r["cs_text"] for r in train} & {r["cs_text"] for r in validation}:
        raise ValueError("train/validation target overlap")
    heldout = {r["id"] for r in validation}
    if any(heldout.intersection(r.get("parent_ids", []) + r["lineage"]) for r in train):
        raise ValueError("held-out parent in training")


def mix(authentic: list[dict[str, Any]], synthetic: list[dict[str, Any]], fraction: float,
        seed: int) -> list[dict[str, Any]]:
    """Keep all authentic rows and sample synthetic rows with replacement if needed."""
    if not authentic or not 0 <= fraction < 1:
        raise ValueError("invalid authentic rows or synthetic fraction")
    count = round(len(authentic) * fraction / (1 - fraction))
    if count and not synthetic:
        raise ValueError("synthetic rows required for requested ratio")
    rng = random.Random(seed)
    rows = authentic + (rng.choices(synthetic, k=count) if count else [])
    rng.shuffle(rows)
    return rows


def encode(row: dict[str, Any], tokenizer: Any, max_length: int) -> dict[str, list[int]]:
    messages = [{"role": "user", "content": "Fordítsd északi csángó nyelvjárásra:\n" + row["hu"]}]
    prefix = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    full = tokenizer.apply_chat_template(
        messages + [{"role": "assistant", "content": row["cs_text"]}],
        tokenize=True, add_generation_prompt=False,
    )
    if full[:len(prefix)] != prefix or len(full) <= len(prefix):
        raise ValueError("chat template does not expose a target-only token boundary")
    if len(full) > max_length:
        raise ValueError("sequence exceeds max_length")
    return {"input_ids": full, "attention_mask": [1] * len(full),
            "labels": [-100] * len(prefix) + full[len(prefix):]}
