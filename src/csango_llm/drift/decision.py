"""Compare immutable training snapshots and recommend retraining locally."""

import argparse
import json
import math
import os
from collections import Counter
from pathlib import Path

from csango_llm.data.processing.v1_research import clean, jsonl, sha


def load_training(manifest: bytes, training: bytes) -> tuple[dict, list[dict]]:
    receipt = json.loads(manifest)
    if receipt.get("kind") != "private_weak_research" or receipt["sha256"]["train"] != sha(
        training
    ):
        raise ValueError("training snapshot checksum differs")
    rows = jsonl(training)
    if any(r.get("split") != "train" for r in rows) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("invalid training records")
    return receipt, rows


def js(a: Counter, b: Counter) -> float | None:
    """Jensen-Shannon divergence in bits. Empty distributions are unavailable."""
    na, nb = sum(a.values()), sum(b.values())
    if not na or not nb:
        return None
    result = 0.0
    for key in sorted(a.keys() | b.keys()):
        p, q = a[key] / na, b[key] / nb
        m = (p + q) / 2
        result += ((p * math.log2(p / m) if p else 0) + (q * math.log2(q / m) if q else 0)) / 2
    return result


def village_metadata(manifest: bytes, candidates: bytes) -> dict[str, str]:
    receipt = json.loads(manifest)
    if receipt.get("input_sha256", {}).get("train_candidates") != sha(candidates):
        raise ValueError("source metadata checksum differs")
    rows = jsonl(candidates)
    if any(r["split"] != "train" for r in rows):
        raise ValueError("training metadata only")
    return {r["id"]: r["settlement"] for r in rows if r.get("settlement")}


def distribution(rows: list[dict], villages: dict[str, str] | None = None) -> dict[str, Counter]:
    result = {"length": Counter(), "character_trigram": Counter(), "village": Counter()}
    for row in rows:
        text = clean(row["cs_text"]).casefold()
        n = len(text.split())
        result["length"]["1-3" if n <= 3 else "4-10" if n <= 10 else "11+"] += 1
        result["character_trigram"].update(text[i : i + 3] for i in range(len(text) - 2))
        if villages and row["id"] in villages:
            result["village"][villages[row["id"]]] += 1
    return result


def decide(
    old: tuple[bytes, bytes],
    new: tuple[bytes, bytes],
    *,
    min_samples: int = 30,
    min_new: int = 50,
    min_changes: int = 10,
    threshold: float = 0.15,
    villages: tuple[dict, dict] | None = None,
) -> dict:
    if min(min_samples, min_new, min_changes) < 1 or not 0 < threshold <= 1:
        raise ValueError("invalid drift policy")
    om, before = load_training(*old)
    nm, after = load_training(*new)
    if om["version"] == nm["version"] and sha(old[1]) != sha(new[1]):
        raise ValueError("same version has different training data")
    a, b = ({r["id"]: r for r in rows} for rows in (before, after))
    added, removed = len(b.keys() - a.keys()), len(a.keys() - b.keys())
    changed = sum(a[k] != b[k] for k in a.keys() & b.keys())
    da = distribution(before, villages[0] if villages else None)
    db = distribution(after, villages[1] if villages else None)
    metrics = {k: js(da[k], db[k]) for k in da}
    reasons = []
    if added >= min_new:
        reasons.append("new_pairs")
    if removed + changed >= min_changes:
        reasons.append("corrections_or_removals")
    if min(len(before), len(after)) >= min_samples:
        reasons.extend(k + "_shift" for k, v in metrics.items() if v is not None and v >= threshold)
    return {
        "schema_version": 1,
        "old_version": om["version"],
        "new_version": nm["version"],
        "old_train_sha256": sha(old[1]),
        "new_train_sha256": sha(new[1]),
        "counts": {"added": added, "removed": removed, "changed": changed},
        "js_bits": metrics,
        "policy": {
            "min_samples": min_samples,
            "min_new": min_new,
            "min_changes": min_changes,
            "threshold": threshold,
        },
        "retrain": bool(reasons),
        "reasons": reasons,
        "test_accessed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-samples", type=int, default=30)
    parser.add_argument("--min-new", type=int, default=50)
    parser.add_argument("--min-changes", type=int, default=10)
    parser.add_argument("--threshold", type=float, default=0.15)
    parser.add_argument("--old-candidates", type=Path)
    parser.add_argument("--new-candidates", type=Path)
    args = parser.parse_args()
    if bool(args.old_candidates) != bool(args.new_candidates):
        parser.error("both candidate metadata files are required")
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(root):
        parser.error("output must be under private research storage")

    def read(path: Path) -> tuple[bytes, bytes]:
        return (path / "manifest.json").read_bytes(), (path / "train.jsonl").read_bytes()

    old, new = read(args.old), read(args.new)
    villages = None
    if args.old_candidates and args.new_candidates:
        villages = (
            village_metadata(old[0], args.old_candidates.read_bytes()),
            village_metadata(new[0], args.new_candidates.read_bytes()),
        )
    result = decide(
        old,
        new,
        min_samples=args.min_samples,
        min_new=args.min_new,
        min_changes=args.min_changes,
        threshold=args.threshold,
        villages=villages,
    )
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
    print(json.dumps({"retrain": result["retrain"], "reasons": result["reasons"]}))


if __name__ == "__main__":
    main()
