"""Summarize frozen source assignments without opening transcript payloads."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SPLITS = ("train", "validation", "test")
ASSIGNMENT_FIELDS = {
    "id", "source_id", "source_locator", "lineage", "rights_ref", "language", "dialect",
    "settlement", "provenance_type", "document_group", "speaker_group", "quality_status",
    "schema_version", "dataset_version", "group_id", "split",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def summarize(
    assignments: bytes, manifest: bytes, audit: bytes, quarantine: bytes, *,
    manifest_sha256: str, quarantine_sha256: str, generated_at: str,
) -> dict[str, Any]:
    """Verify frozen metadata and return only aggregate source-candidate counts."""
    if sha(manifest) != manifest_sha256 or sha(quarantine) != quarantine_sha256:
        raise ValueError("pinned metadata checksum differs")
    m, a, q = (json.loads(data) for data in (manifest, audit, quarantine))
    if m.get("input_kind") != "raw_transcript":
        raise ValueError("source-only B07 manifest required")
    if sha(assignments) != m.get("assignment_sha256") or sha(audit) != m.get("audit_sha256"):
        raise ValueError("assignment or audit checksum differs")
    if q.get("assignment_sha256") != sha(assignments):
        raise ValueError("quarantine belongs to a different assignment")
    version = m.get("dataset_version")
    if not isinstance(version, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}", version
    ):
        raise ValueError("invalid dataset version")
    rows = [json.loads(line) for line in assignments.splitlines() if line.strip()]
    by_id: dict[str, dict] = {}
    groups: dict[tuple[str, str], str] = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) - ASSIGNMENT_FIELDS:
            raise ValueError("unexpected assignment fields")
        ident, split = row.get("id"), row.get("split")
        if not isinstance(ident, str) or not ident or ident in by_id or split not in SPLITS:
            raise ValueError("invalid or duplicate assignment")
        if row.get("dataset_version") != version or not row.get("group_id"):
            raise ValueError("invalid assignment version or group")
        by_id[ident] = row
        for field in ("group_id", "document_group", "speaker_group"):
            value = row.get(field)
            if value and groups.setdefault((field, value), split) != split:
                raise ValueError("cross-split group")
    sessions = m.get("sessions", {})
    if not isinstance(sessions, dict) or set(sessions) - set(by_id):
        raise ValueError("invalid session metadata")
    session_splits: dict[str, str] = {}
    for ident, session in sessions.items():
        split = by_id[ident]["split"]
        if (not isinstance(session, str) or not session
                or session_splits.setdefault(session, split) != split):
            raise ValueError("cross-split or invalid session")
    excluded = q.get("excluded_ids")
    if (not isinstance(excluded, list) or any(not isinstance(i, str) for i in excluded)
            or len(set(excluded)) != len(excluded) or set(excluded) - set(by_id)):
        raise ValueError("invalid quarantine IDs")
    excluded_ids = set(excluded)
    for name in ("exact_links", "near_links", "review_candidates", "cross_split_review_candidates"):
        links = a.get(name)
        if not isinstance(links, list):
            raise ValueError("missing duplicate audit")
        for link in links:
            if not isinstance(link, list) or len(link) < 2 or any(i not in by_id for i in link[:2]):
                raise ValueError("invalid duplicate link")
            x, y = link[:2]
            if by_id[x]["split"] != by_id[y]["split"]:
                if name in ("exact_links", "near_links"):
                    raise ValueError("cross-split confirmed duplicate")
                if not {x, y} <= excluded_ids:
                    raise ValueError("cross-split review link not quarantined")
    counts = Counter(row["split"] for row in rows)
    if a.get("counts") != {split: counts[split] for split in SPLITS}:
        raise ValueError("audit counts differ")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", generated_at):
        raise ValueError("invalid timestamp")
    datetime.strptime(generated_at, "%Y-%m-%dT%H:%M:%SZ")
    retained = Counter(row["split"] for ident, row in by_id.items() if ident not in excluded_ids)
    return {
        "schema_version": "1.1.0", "kind": "real", "basis": "source_candidates",
        "dataset_version": version, "manifest_sha256": sha(manifest),
        "generated_at": generated_at, "isolation": "verified",
        "source_count": len(rows), "quarantined": len(excluded_ids),
        "splits": {s: {"count": retained[s], "origins": None, "lengths": None} for s in SPLITS},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assignments", "manifest", "audit", "quarantine", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--quarantine-sha256", required=True)
    args = parser.parse_args()
    try:
        result = summarize(
            args.assignments.read_bytes(), args.manifest.read_bytes(), args.audit.read_bytes(),
            args.quarantine.read_bytes(), manifest_sha256=args.manifest_sha256,
            quarantine_sha256=args.quarantine_sha256,
            generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(result, out, indent=2)
            out.write("\n")
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(2, "Could not verify metadata or write a new output file.\n")


if __name__ == "__main__":
    main()
