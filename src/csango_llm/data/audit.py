"""Verify release files in isolated storage and emit aggregate audit results."""

from __future__ import annotations

import argparse
import hashlib
import json
import unicodedata
from collections import Counter
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

ACTIONS = ("collect", "store", "train", "evaluate", "external_process", "distribute_data",
           "distribute_derivatives", "distribute_weights")
VILLAGES = {"Jugán", "Kelgyest", "Szabófalva"}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def child(root: Path, name: str) -> Path:
    relative = Path(name)
    path = (root / relative).resolve()
    if relative.is_absolute() or ".." in relative.parts or not path.is_relative_to(root.resolve()):
        raise ValueError("path outside audit root")
    return path


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def audit(spec: dict[str, Any], root: Path, contracts: Path, *, pair_budget: int = 2_000_000
          ) -> dict[str, Any]:
    """Audit locally. The result contains no text, source IDs or record IDs."""
    if pair_budget < 1:
        raise ValueError("positive pair budget required")
    issues: Counter[str] = Counter()
    validators = {}
    for kind in ("source_registry", "benchmark_manifest", "sentence_pair", "synthetic_pair"):
        schema = json.loads((contracts / f"{kind}.schema.json").read_text(encoding="utf-8"))
        validators[kind] = Draft202012Validator(schema)

    def valid(kind: str, record: Any) -> bool:
        return validators[kind].is_valid(record)

    def jsonl(path: Path) -> list[Any]:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    registry = {}
    for source in jsonl(child(root, spec["registry"])):
        if not valid("source_registry", source) or source["id"] in registry:
            issues["invalid_registry"] += 1
            continue
        registry[source["id"]] = source

    def permitted(ref: str, action: str) -> bool:
        if ref not in registry:
            return False
        right = registry[ref]["rights"][action]
        try:
            date.fromisoformat(right["evidence_date"])
        except (TypeError, ValueError):
            return False
        return right["value"] == "allowed" and bool(right["evidence"])

    quarantine: set[str] = set()
    if not spec.get("quarantine") or not spec.get("quarantine_sha256"):
        issues["missing_quarantine"] += 1
    else:
        path = child(root, spec["quarantine"])
        if digest(path) != spec["quarantine_sha256"]:
            issues["quarantine_checksum"] += 1
        else:
            ids = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
                issues["invalid_quarantine"] += 1
            else:
                quarantine.update(ids)

    lineage: dict[str, Any] = {}
    if spec.get("lineage"):
        for item in jsonl(child(root, spec["lineage"])):
            if (
                not isinstance(item, dict)
                or not all(isinstance(item.get(k), str) and item[k]
                           for k in ("id", "kind", "split", "source_id", "rights_ref", "version"))
                or not isinstance(item.get("parent_ids"), list)
                or not all(isinstance(p, str) and p for p in item["parent_ids"])
                or item["id"] in lineage
            ):
                issues["invalid_lineage_index"] += 1
                continue
            lineage[item["id"]] = item
    lineage_sources = {item["source_id"] for item in lineage.values()}
    rows = []
    artifacts = []
    seen_ids: set[str] = set()
    for entry in spec["artifacts"]:
        manifest_path = child(root, entry["manifest"])
        if digest(manifest_path) != entry["sha256"]:
            issues["manifest_checksum"] += 1
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        kind = entry["kind"]
        if kind not in ("authentic", "synthetic") or not valid("benchmark_manifest", manifest):
            issues["invalid_manifest"] += 1
            continue
        split = manifest["split"]
        if kind == "synthetic" and split != "train":
            issues["synthetic_heldout"] += 1
        action = "train" if split == "train" else "evaluate"
        count = 0
        sources = Counter()
        villages = Counter()
        refs: set[str] = set()
        for item in manifest["files"]:
            path = child(manifest_path.parent, item["path"])
            if digest(path) != item["sha256"]:
                issues["file_checksum"] += 1
                continue
            records = jsonl(path)
            if len(records) != item["count"]:
                issues["file_count"] += 1
            for row in records:
                schema = "sentence_pair" if kind == "authentic" else "synthetic_pair"
                if not valid(schema, row):
                    issues["invalid_record"] += 1
                    continue
                if row["split"] != split or row["quality_status"] != "accepted":
                    issues["split_or_quality"] += 1
                    continue
                if row["id"] in seen_ids:
                    issues["duplicate_id"] += 1
                seen_ids.add(row["id"])
                if not permitted(row["rights_ref"], action):
                    issues["rights_" + action] += 1
                expected = "attested" if kind == "authentic" else "synthetic"
                if row["provenance_type"] != expected or row["target_origin"] != expected:
                    issues["provenance"] += 1
                parents = row["lineage"] + row.get("parent_ids", [])
                if row["id"] in quarantine or quarantine.intersection(parents):
                    issues["quarantine_overlap"] += 1
                if not parents:
                    issues["missing_lineage"] += 1
                if row["source_id"] not in lineage_sources:
                    issues["untraced_source"] += 1
                rows.append(row | {"_parents": parents})
                count += 1
                refs.add(row["rights_ref"])
                sources[row["source_id"]] += 1
                villages[row["settlement"] if row["settlement"] in VILLAGES else "other"] += 1
        actions = {a: "PASS" if refs and all(permitted(r, a) for r in refs) else "BLOCK"
                   for a in ACTIONS}
        if actions["store"] == "BLOCK" or actions["collect"] == "BLOCK":
            issues["collection_or_storage_rights"] += 1
        artifacts.append({"kind": kind, "split": split, "count": count,
                          "required_action": action, "action_status": actions,
                          "source_count": len(sources),
                          "source_distribution": sorted(sources.values(), reverse=True),
                          "villages": dict(villages), "domain": "unverified"})

    by_id = {r["id"]: r for r in rows}
    if {a["split"] for a in artifacts if a["kind"] == "authentic"} != {
        "train", "validation", "test"
    }:
        issues["missing_authentic_split"] += 1
    if not any(a["kind"] == "synthetic" for a in artifacts):
        issues["missing_synthetic_release"] += 1

    def trace(parent: str, split: str, visiting: set[str]) -> bool:
        if parent in visiting or parent in quarantine:
            return False
        item = by_id.get(parent) or lineage.get(parent)
        if item is None or item["split"] != split:
            return False
        if not permitted(item["rights_ref"], "train" if split == "train" else "evaluate"):
            return False
        parents = item.get("_parents", item.get("parent_ids", []))
        if not parents:
            return item.get("kind") == "raw"
        return all(trace(p, split, visiting | {parent}) for p in parents)

    for row in rows:
        if any(not trace(p, row["split"], {row["id"]}) for p in row["_parents"]):
            issues["invalid_or_cross_split_lineage"] += 1
    groups: dict[tuple[str, str], str] = {}
    exact: dict[str, str] = {}
    for row in rows:
        for field in ("document_group", "speaker_group"):
            if row[field]:
                key = (field, row[field])
                if key in groups and groups[key] != row["split"]:
                    issues["group_overlap"] += 1
                groups[key] = row["split"]
        for field in ("hu", "cs_text"):
            key_text = normalized(row[field])
            if key_text in exact and exact[key_text] != row["split"]:
                issues["exact_overlap"] += 1
            exact[key_text] = row["split"]

    comparisons = near = review = 0
    exhausted = False
    for i, left in enumerate(rows):
        for right in rows[i + 1:]:
            if left["split"] == right["split"]:
                continue
            for field in ("hu", "cs_text"):
                a, b = normalized(left[field]), normalized(right[field])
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
        if exhausted:
            break
    if near:
        issues["near_overlap"] += near
    if review:
        issues["similarity_review"] += review
    if exhausted:
        issues["similarity_budget_exhausted"] += 1
    if not rows:
        issues["no_release_records"] += 1
    rights = {action: sum(permitted(ref, action) for ref in registry) for action in ACTIONS}
    return {"schema_version": 1, "status": "BLOCK" if issues else "PASS",
            "artifacts": artifacts, "issues": dict(sorted(issues.items())),
            "rights_allowed_source_counts": rights, "source_count": len(registry),
            "similarity": {"near_threshold": 0.9, "review_threshold": 0.8,
                           "min_chars": 12, "comparisons": comparisons,
                           "budget_exhausted": exhausted},
            "limitations": ["Rights evidence requires independent steward review.",
                            "Domain balance and public repository secrets require manual review.",
                            "Run in authorized isolated storage. Test stays sealed from training."]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--contracts", type=Path, default=Path("contracts"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pair-budget", type=int, default=2_000_000)
    args = parser.parse_args()
    report = audit(json.loads(args.spec.read_text(encoding="utf-8")), args.spec.parent,
                   args.contracts, pair_budget=args.pair_budget)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, sort_keys=True)
        out.write("\n")
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
