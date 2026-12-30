"""Audit a private weak research release without opening its sealed test payload."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

ACTIONS = ("collect", "store", "train", "evaluate", "external_process",
           "distribute_data", "distribute_derivatives", "distribute_weights")


def digest(path: Path) -> str:
    if path.resolve().name.casefold() == "test.jsonl":
        raise ValueError("sealed payload access forbidden")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path: Path) -> Any:
    if path.resolve().name.casefold() == "test.jsonl":
        raise ValueError("sealed payload access forbidden")
    return json.loads(path.read_text(encoding="utf-8"))


def read_lines(path: Path) -> list[Any]:
    if path.resolve().name.casefold() == "test.jsonl":
        raise ValueError("sealed payload access forbidden")
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def audit_weak(
    release: Path,
    assignments: Path,
    quarantine: Path,
    registry: Path,
    *,
    manifest_sha256: str,
    sealed_manifest_sha256: str,
    pair_budget: int = 2_000_000,
) -> dict[str, Any]:
    """Return aggregate findings only. The sealed payload is never opened or hashed."""
    if pair_budget < 1:
        raise ValueError("positive pair budget required")
    issues: Counter[str] = Counter()
    if digest(release / "manifest.json") != manifest_sha256:
        raise ValueError("release manifest checksum differs")
    if digest(release / "sealed-test" / "manifest.json") != sealed_manifest_sha256:
        raise ValueError("sealed receipt checksum differs")
    manifest = read_json(release / "manifest.json")
    sealed = read_json(release / "sealed-test" / "manifest.json")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", str(manifest.get("version", ""))):
        raise ValueError("invalid version")
    if (manifest.get("kind") != "private_weak_research"
            or manifest.get("label_strength") != "weak"
            or manifest.get("independent_validation") is not False
            or manifest.get("test_payload_accessed") is not False):
        issues["release_contract"] += 1
    if (sealed.get("kind") != "sealed_private_test"
            or sealed.get("selection_allowed") is not False
            or sealed.get("label_strength") != "weak"
            or sealed.get("independent_validation") is not False
            or not re.fullmatch(r"[a-f0-9]{64}", str(sealed.get("sha256", "")))
            or sealed.get("count") != manifest["counts"]["test"]):
        issues["sealed_contract"] += 1
    inputs = {"assignments": digest(assignments), "quarantine": digest(quarantine),
              "registry": digest(registry)}
    for key, value in inputs.items():
        if manifest["input_sha256"].get(key) != value or sealed["input_sha256"].get(key) != value:
            issues["input_checksum"] += 1
    if (manifest.get("assignment_sha256") != inputs["assignments"]
            or manifest.get("quarantine_sha256") != inputs["quarantine"]):
        issues["frozen_checksum"] += 1
    if (sealed["input_sha256"].get("reference_manifest") != manifest_sha256
            or sealed["input_sha256"].get("manifest") != manifest["input_sha256"].get("manifest")
            or not re.fullmatch(r"[a-f0-9]{64}", str(sealed["input_sha256"].get("prelabels", "")))
            or not re.fullmatch(
                r"[a-f0-9]{64}", str(manifest["prelabel_evidence"].get("test", ""))
            )):
        issues["sealed_reference"] += 1

    q = read_json(quarantine)
    if q.get("assignment_sha256") != inputs["assignments"]:
        issues["quarantine_assignment"] += 1
    excluded = set(q["excluded_ids"])
    source = read_json(registry)
    rights = source["rights"]

    def permitted(action: str) -> bool:
        right = rights.get(action, {})
        try:
            date.fromisoformat(right["evidence_date"])
        except (KeyError, TypeError, ValueError):
            return False
        return right.get("value") == "allowed" and bool(right.get("evidence"))

    actions = {action: "PASS" if permitted(action) else "BLOCK" for action in ACTIONS}
    for action in ("collect", "store", "train", "evaluate"):
        if actions[action] == "BLOCK":
            issues["rights_" + action] += 1

    by_id: dict[str, Any] = {}
    groups: dict[tuple[str, str], str] = {}
    for row in read_lines(assignments):
        if row["id"] in by_id:
            issues["duplicate_assignment"] += 1
        by_id[row["id"]] = row
        split = row["split"]
        if split not in ("train", "validation", "test"):
            issues["invalid_assignment_split"] += 1
        for field in ("group_id", "document_group", "speaker_group"):
            if row.get(field):
                key = (field, row[field])
                if key in groups and groups[key] != split:
                    issues["assignment_group_overlap"] += 1
                groups[key] = split

    def assignment_id(record_id: str) -> str | None:
        candidate = record_id
        while candidate:
            if candidate in by_id:
                return candidate
            candidate = candidate.rpartition(":")[0]
        return None

    seen: set[str] = set()
    exact: dict[str, str] = {}
    texts: dict[str, list[tuple[str, str]]] = {"train": [], "validation": []}
    counts: dict[str, int] = {}
    uncertain: dict[str, int] = {}
    for split in texts:
        path = release / (split + ".jsonl")
        checksum = digest(path)
        if (checksum != manifest["sha256"].get(split)
                or checksum != sealed["input_sha256"].get("reference_" + split)):
            issues["split_checksum"] += 1
            continue
        rows = read_lines(path)
        counts[split] = len(rows)
        uncertain[split] = 0
        if len(rows) != manifest["counts"].get(split):
            issues["split_count"] += 1
        for row in rows:
            rid = row["id"]
            parent = assignment_id(rid)
            if rid in seen:
                issues["duplicate_id"] += 1
            seen.add(rid)
            if parent is None:
                issues["missing_assignment"] += 1
            else:
                assignment = by_id[parent]
                if (assignment["split"] != split or row["split"] != split
                        or assignment["group_id"] != row["group_id"]):
                    issues["split_or_group"] += 1
                if assignment["rights_ref"] != source["id"]:
                    issues["rights_reference"] += 1
            if rid in excluded or parent in excluded:
                issues["quarantine_overlap"] += 1
            if (row.get("label_strength") != "weak"
                    or row.get("target_origin") != "attested"
                    or row.get("source_origin") != "synthetic"
                    or row.get("independently_validated", False) is not False):
                issues["label_provenance"] += 1
            uncertain[split] += row.get("model_uncertain") is True
            for field in ("hu", "cs_text"):
                value = normalize(row[field])
                if not value:
                    issues["empty_text"] += 1
                    continue
                if value in exact and exact[value] != split:
                    issues["exact_overlap"] += 1
                exact[value] = split
                texts[split].append((field, value))

    comparisons = near = review = 0
    exhausted = False
    for _, a in texts["train"]:
        for _, b in texts["validation"]:
            if a == b or min(len(a), len(b)) < 12:
                continue
            if 2 * min(len(a), len(b)) / (len(a) + len(b)) < 0.8:
                continue
            if comparisons >= pair_budget:
                exhausted = True
                break
            comparisons += 1
            matcher = SequenceMatcher(None, a, b, autojunk=False)
            if matcher.quick_ratio() >= 0.8:
                score = matcher.ratio()
                near += score >= 0.9
                review += 0.8 <= score < 0.9
        if exhausted:
            break
    if near:
        issues["near_overlap"] += near
    if review:
        issues["similarity_review"] += review
    if exhausted:
        issues["similarity_budget_exhausted"] += 1
    if not counts.get("train") or not counts.get("validation"):
        issues["missing_paired_split"] += 1
    return {
        "schema_version": 1, "status": "BLOCK" if issues else "PASS",
        "scope": "private_weak_research", "version": manifest["version"],
        "counts": counts, "sealed_test_count": sealed["count"],
        "uncertain": uncertain, "issues": dict(sorted(issues.items())),
        "rights": actions, "independent_validation": False,
        "test_payload_accessed": False, "test_payload_checksum_verified": False,
        "similarity": {"near_threshold": 0.9, "review_threshold": 0.8, "min_chars": 12,
                       "comparisons": comparisons, "budget_exhausted": exhausted},
        "limitations": [
            "Test integrity relies on the sealed receipt and its reference hashes.",
            "The sealed prelabel hash binds filtered input, not the full prelabel file.",
            "Owner-directed weak labels do not establish independent validation.",
            "Rights evidence and public release permissions require separate review.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("release", "assignments", "quarantine", "registry", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--sealed-manifest-sha256", required=True)
    parser.add_argument("--pair-budget", type=int, default=2_000_000)
    args = parser.parse_args()
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not all(getattr(args, name).resolve().is_relative_to(root)
               for name in ("release", "assignments", "quarantine", "registry", "output")):
        parser.error("all paths must be within private research storage")
    try:
        report = audit_weak(args.release, args.assignments, args.quarantine, args.registry,
                            manifest_sha256=args.manifest_sha256,
                            sealed_manifest_sha256=args.sealed_manifest_sha256,
                            pair_budget=args.pair_budget)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(2, "Audit failed while reading or writing private inputs.\n")
    print(json.dumps({"status": report["status"], "issues": report["issues"]}))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

