"""Import explicitly reviewed corpus alignments for the B06 extractor."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from typing import Any

from .extract import extract


def record_hash(record: dict[str, Any]) -> str:
    data = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def import_alignments(
    records_bytes: bytes, reviews_bytes: bytes, *, records_sha256: str, reviews_sha256: str,
    assignments: Mapping[str, Mapping[str, Any]], registries: Mapping[str, Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Bind human decisions to exact records and verify them with the B06 extractor.

    Only corpus records are supported. The caller supplies authorized private
    bytes and independently pinned hashes. The output remains local.
    """
    for data, expected in ((records_bytes, records_sha256), (reviews_bytes, reviews_sha256)):
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("input checksum differs")
    records = [json.loads(line) for line in records_bytes.splitlines() if line.strip()]
    index = {r["id"]: r for r in records}
    if len(index) != len(records):
        raise ValueError("duplicate record")
    reviews = json.loads(reviews_bytes)
    if (not isinstance(reviews, dict) or reviews.get("records_sha256") != records_sha256
            or reviews.get("review_type") not in ("owner_local", "linguist")
            or type(reviews.get("independently_validated")) is not bool
            or not isinstance(reviews.get("entries"), list)):
        raise ValueError("invalid review provenance")
    if reviews["review_type"] == "owner_local" and reviews["independently_validated"]:
        raise ValueError("owner review cannot establish independence")
    if reviews["review_type"] == "linguist" and not reviews.get("qualification_ref"):
        raise ValueError("linguist qualification reference required")
    if reviews["independently_validated"] and not reviews.get("independence_ref"):
        raise ValueError("independence reference required")
    items = []
    seen: set[tuple[str, str, str]] = set()
    skipped: Counter[str] = Counter()
    for entry in reviews["entries"]:
        if not isinstance(entry, dict):
            raise ValueError("invalid review entry")
        ident = entry.get("record_id")
        if not isinstance(ident, str):
            raise ValueError("record binding differs")
        record = index.get(ident)
        if not record or entry.get("record_sha256") != record_hash(record):
            raise ValueError("record binding differs")
        status = entry.get("status")
        if status not in ("accepted", "uncertain", "rejected", "unreviewed"):
            raise ValueError("invalid decision")
        if status != "accepted":
            skipped[status] += 1
            continue
        alignment = entry.get("alignment")
        if (not isinstance(alignment, dict) or alignment.get("status") != "accepted"
                or not isinstance(alignment.get("review_ref"), str)
                or not alignment["review_ref"].strip()):
            raise ValueError("explicit accepted alignment required")
        aid = entry.get("assignment_id")
        if not isinstance(aid, str) or aid not in assignments:
            raise ValueError("assignment missing")
        key = (ident, str(alignment.get("hu")), str(alignment.get("cs")))
        if key in seen:
            raise ValueError("duplicate alignment")
        seen.add(key)
        item = {"kind": "corpus", "record": record, "assignment_id": aid,
                "alignment": alignment}
        entries, audit = extract([item], assignments, registries)
        if not entries:
            skipped.update(audit["rejections"])
            continue
        items.append(item)
    return items, {"imported": len(items), "skipped": dict(skipped),
                   "records_sha256": records_sha256, "reviews_sha256": reviews_sha256,
                   "review_type": reviews["review_type"],
                   "independently_validated": reviews["independently_validated"]}
