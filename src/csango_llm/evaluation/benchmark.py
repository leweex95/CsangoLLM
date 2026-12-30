"""Freeze benchmark metadata and open only the requested, authorized split."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def freeze(
    assignments: Sequence[Mapping[str, Any]],
    split_manifest: Mapping[str, Any],
    audit: Mapping[str, Any],
    files: Mapping[str, Mapping[str, Any]],
    approved_rights: set[str],
    quarantine: set[str],
    protocol: Mapping[str, Any],
) -> dict[str, Any]:
    """Freeze metadata only. File hashes must come from the authorized data custodian.

    The B07 assignment and audit hashes use canonical JSON with trailing newlines.
    No split payload is opened here, including the final test payload.
    """
    rows = list(assignments)
    if _sha(b"".join(canonical(r) + b"\n" for r in rows)) != split_manifest["assignment_sha256"]:
        raise ValueError("assignment checksum mismatch")
    if _sha(canonical(audit) + b"\n") != split_manifest["audit_sha256"]:
        raise ValueError("audit checksum mismatch")
    if split_manifest.get("input_kind", "sentence_pair") != "sentence_pair":
        raise ValueError("sentence pair release required")
    if audit.get("cross_split_groups") or audit.get("confirmed_cross_split_duplicates") != 0:
        raise ValueError("cross split contamination")
    if audit.get("cross_split_review_candidates"):
        raise ValueError("unresolved cross split duplicate review")
    if not audit.get("minimum_groups_met"):
        raise ValueError("insufficient independent groups")
    blocked = quarantine | {e["id"] for e in audit.get("exclusions", [])}
    ids: set[str] = set()
    groups: dict[str, str] = {}
    linked: dict[tuple[str, str], str] = {}
    counts: Counter[str] = Counter()
    villages: Counter[tuple[str, str]] = Counter()
    for row in rows:
        i, s, g = row["id"], row["split"], row["group_id"]
        if i in ids or i in blocked or not g or s not in ("train", "validation", "test"):
            raise ValueError("duplicate, quarantined or invalid assignment")
        if row.get("dataset_version") != split_manifest["dataset_version"]:
            raise ValueError("dataset version mismatch")
        if row.get("rights_ref") not in approved_rights:
            raise ValueError("evaluation rights not approved")
        if row.get("quality_status") != "accepted" or row.get("provenance_type") != "attested":
            raise ValueError("primary benchmark requires reviewed attested assignments")
        if groups.setdefault(g, s) != s:
            raise ValueError("cross split group")
        for field in ("speaker_group", "document_group"):
            if row.get(field) and linked.setdefault((field, row[field]), s) != s:
                raise ValueError("cross split source group")
        session = split_manifest.get("sessions", {}).get(i)
        if session and linked.setdefault(("session", session), s) != s:
            raise ValueError("cross split session")
        ids.add(i)
        counts[s] += 1
        villages[s, row.get("settlement") or "unknown"] += 1
    for key in ("exact_links", "near_links", "review_candidates"):
        lookup = {r["id"]: r["split"] for r in rows}
        for link in audit.get(key, []):
            if lookup.get(link[0]) != lookup.get(link[1]):
                raise ValueError("cross split duplicate or unresolved review")
    if set(files) != {"validation", "test"}:
        raise ValueError("validation and sealed test metadata required")
    for s, entry in files.items():
        h = entry.get("sha256", "")
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            raise ValueError("invalid file checksum")
        if entry.get("count") != counts[s] or not counts[s]:
            raise ValueError("empty split or count mismatch")
    required = {
        "prompt",
        "decoding",
        "seed",
        "bootstrap",
        "base_model",
        "base_revision",
        "comparisons",
        "primary_metric",
        "guardrail",
        "success_criterion",
    }
    if not required <= protocol.keys() or protocol["primary_metric"] != "chrF++":
        raise ValueError("incomplete protocol")
    variants = protocol["comparisons"]
    if (
        not isinstance(variants, list)
        or "base" not in variants
        or len(set(variants)) != len(variants)
    ):
        raise ValueError("unique comparisons including base required")
    if type(protocol["bootstrap"]) is not int or protocol["bootstrap"] < 0:
        raise ValueError("invalid bootstrap count")
    record_hashes = split_manifest["record_hashes"]
    if not ids <= record_hashes.keys():
        raise ValueError("missing source record hashes")
    result = {
        "version": "e03-v1",
        "dataset_version": split_manifest["dataset_version"],
        "split_manifest_sha256": digest(split_manifest),
        "assignment_sha256": split_manifest["assignment_sha256"],
        "audit_sha256": split_manifest["audit_sha256"],
        "files": dict(files),
        "protocol": dict(protocol),
        "assignments": [{k: r[k] for k in ("id", "split", "group_id", "settlement")} for r in rows],
        "record_hashes": {r["id"]: record_hashes[r["id"]] for r in rows if r["split"] != "train"},
        "counts": dict(counts),
        "village_counts": {
            v: {s: n for (s, w), n in sorted(villages.items()) if w == v}
            for v in sorted({v for _, v in villages})
        },
        "quarantine_sha256": digest(sorted(blocked)),
        "test_target": 100,
        "test_target_met": counts["test"] >= 100,
    }
    return result | {"sha256": digest(result)}


def open_split(
    directory: Path,
    frozen: Mapping[str, Any],
    expected_sha256: str,
    split: str,
    *,
    phase: str = "development",
    selected: str | None = None,
) -> list[dict[str, Any]]:
    """Open fixed filenames only. E10 caller must enforce selection and one-time access."""
    body = {k: v for k, v in frozen.items() if k != "sha256"}
    if digest(body) != expected_sha256 or frozen.get("sha256") != expected_sha256:
        raise ValueError("frozen manifest checksum mismatch")
    if split not in ("validation", "test"):
        raise ValueError("evaluation split required")
    if split == "test" and (
        phase != "E10" or not selected or selected not in frozen["protocol"]["comparisons"]
    ):
        raise PermissionError("test sealed until E10 selection")
    data = (directory / split / "records.jsonl").read_bytes()
    if _sha(data) != frozen["files"][split]["sha256"]:
        raise ValueError("split checksum mismatch")
    expected = {r["id"]: r for r in frozen["assignments"] if r["split"] == split}
    result = [json.loads(line) for line in data.splitlines() if line.strip()]
    if len(result) != len(expected) or {r["id"] for r in result} != set(expected):
        raise ValueError("split IDs differ from frozen assignments")
    for r in result:
        if digest(r) != frozen["record_hashes"][r["id"]]:
            raise ValueError("reference record differs from frozen source")
        if not isinstance(r.get("hu"), str) or not r["hu"].strip():
            raise ValueError("missing source")
        if not isinstance(r.get("cs_text"), str) or not r["cs_text"].strip():
            raise ValueError("missing reference")
        r.update(group_id=expected[r["id"]]["group_id"], settlement=expected[r["id"]]["settlement"])
    return sorted(result, key=lambda r: r["id"])
