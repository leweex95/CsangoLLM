"""Validate and persist official private dataset releases."""

import hashlib
import json
import re
from pathlib import Path

from csango_llm.data.processing.v1_research import clean

SPLITS = ("train", "validation", "test")
EXCLUDED = {"romanian", "non_original", "low_value", "unintelligible"}


def release_dataset(payload: dict, assignments: dict, excluded: set, destination: Path) -> dict:
    version = payload.get("release_version", "")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version) or payload.get("schema_version") != 1:
        raise ValueError("invalid release version")
    rows, entries = payload["lexicon"], payload["entries"]
    counts = dict.fromkeys(SPLITS, 0)
    seen = set()
    partitions: dict[str, list[dict]] = {s: [] for s in SPLITS}
    groups: dict[str, str] = {}
    texts: dict[str, str] = {}
    for row in rows:
        ident = row["id"]
        record = row.get("record_id", ident)
        split = row.get("split")
        label = entries.get(ident, {})
        assignment = assignments.get(record, {})
        group = assignment.get("group_id")
        if (
            ident in seen
            or ident in excluded
            or record in excluded
            or split not in SPLITS
            or assignment.get("split") != split
            or not isinstance(group, str)
            or not group
            or groups.get(group, split) != split
            or not isinstance(row.get("source"), str)
            or not row["source"].strip()
            or label.get("status") != "reviewed"
            or not isinstance(label.get("translation"), str)
            or not label["translation"].strip()
            or EXCLUDED.intersection(label.get("tags", []))
        ):
            raise ValueError("invalid or unassigned release record")
        seen.add(ident)
        groups[group] = split
        for value in (row["source"], label["translation"]):
            fingerprint = hashlib.sha256(clean(value).casefold().encode()).hexdigest()
            if texts.get(fingerprint, split) != split:
                raise ValueError("cross-split duplicate")
            texts[fingerprint] = split
        counts[split] += 1
        partitions[split].append(
            {
                "id": ident,
                "group_id": group,
                "split": split,
                "hu": label["translation"],
                "cs_text": row["source"],
                "label_strength": "weak",
            }
        )
    if not all(counts.values()) or set(entries) != seen:
        raise ValueError("labeled train, validation and test required")
    if payload.get("counts") != counts:
        raise ValueError("release counts differ")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / version
    target.mkdir(exist_ok=False)
    hashes = {}
    for split, records in partitions.items():
        raw = "".join(
            json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records
        ).encode()
        (target / (split + ".jsonl")).write_bytes(raw)
        hashes[split] = hashlib.sha256(raw).hexdigest()
    manifest = {
        "schema_version": "1.0.0",
        "version": version,
        "kind": "private_weak_research",
        "counts": counts,
        "sha256": hashes,
        "test_payload_accessed": False,
        "validation_paired": True,
        "label_strength": "weak",
    }
    raw = json.dumps(manifest, sort_keys=True).encode()
    (target / "manifest.json").write_bytes(raw)
    receipt = {"version": version, "counts": counts, "sha256": hashlib.sha256(raw).hexdigest()}
    with (destination / (version + ".receipt.json")).open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream)
    return receipt
