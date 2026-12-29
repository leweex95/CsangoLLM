"""Score locally recorded, exact-field visual judgments for a held-out PDF sample."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

FIELDS = (
    "headword", "earliest_year", "attestations", "origin_class",
    "borrowing_language", "senses", "semantic_development", "cross_references",
)


def score(labels: list[str]) -> dict[str, dict[str, Any]]:
    if len(labels) != 50 or any(len(row) != len(FIELDS) for row in labels):
        raise ValueError("Exactly 50 eight-field judgments are required")
    if any(c not in "CNWMX" for row in labels for c in row):
        raise ValueError("Unknown judgment")
    result = {}
    for i, field in enumerate(FIELDS):
        codes = [row[i] for row in labels]
        tp = codes.count("C")
        fp = codes.count("W") + codes.count("X")
        fn = codes.count("W") + codes.count("M")
        result[field] = {
            "tp": tp, "fp": fp, "fn": fn, "true_absent": codes.count("N"),
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "completeness": (tp + fp) / len(codes),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("--pipeline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    judgments = json.loads(args.labels.read_text(encoding="utf-8"))
    if judgments["fields"] != list(FIELDS) or len(manifest["fresh"]) != 50:
        parser.error("Field order or fresh sample size mismatch")
    if len({r["ordinal"] for r in manifest["fresh"]}) != 50:
        parser.error("Fresh sample contains duplicate entries")
    fresh_ids = {r["ordinal"] for r in manifest["fresh"]}
    excluded = manifest.get("excluded_prior_ordinals")
    if (not isinstance(excluded, list) or not excluded or fresh_ids.intersection(excluded)
            or judgments.get("fresh_holdout_verified") is not True):
        parser.error("Fresh holdout and prior exclusions must be independently verified")
    sample_hash = hashlib.sha256(json.dumps(sorted(fresh_ids)).encode()).hexdigest()
    metrics = score(judgments["labels"])
    report = {
        "source_sha256": manifest["source_sha256"],
        "pipeline_version": manifest["pipeline_version"],
        "pipeline_sha256": hashlib.sha256(args.pipeline.read_bytes()).hexdigest(),
        "sample_seed": manifest["fresh_seed"],
        "validated_entries": 50,
        "fresh_holdout_verified": True,
        "sample_sha256": sample_hash,
        "manual_visual_review": judgments.get("manual_visual_review") is True,
        "metrics": metrics,
        "method": "Exact field-group match. W counts as FP and FN, X as FP, M as FN.",
    }
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()

