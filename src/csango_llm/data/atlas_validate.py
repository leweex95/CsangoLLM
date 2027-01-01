"""Summarize private atlas coverage and prepare a stratified review sample."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def evaluate(snapshot, reference):
    groups = {r["id"]: e["id"] for e in snapshot["entries"] for r in e["observations"]}
    counts = Counter()
    seen = set()
    for pair in reference:
        a, b = pair["a"], pair["b"]
        if a == b or a not in groups or b not in groups or type(pair["equivalent"]) is not bool:
            raise ValueError("Invalid reference pair")
        key = tuple(sorted((a, b)))
        if key in seen:
            raise ValueError("Duplicate reference pair")
        seen.add(key)
        predicted, gold = groups[a] == groups[b], pair["equivalent"]
        counts["tp" if predicted and gold else "fp" if predicted else "fn" if gold else "tn"] += 1
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    return {"pairs": len(seen), "confusion": dict(counts),
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None}


def summarize(snapshot):
    entries = snapshot["entries"]
    sample = {}
    coverage = {}
    for village in snapshot["villages"]:
        relevant = [e for e in entries if any(r["village"] == village for r in e["observations"])]
        coverage[village] = {"groups": len(relevant), "tokens": sum(
            r["village"] == village for e in relevant for r in e["observations"])}
        for label, predicate in (
            ("rare", lambda e: e["count"] <= 2),
            ("frequent", lambda e: e["count"] >= 3),
            ("ambiguous", lambda e: bool(e.get("candidates"))),
            ("transcription", lambda e: len(e["variants"]) > 1),
        ):
            pool = [e for e in relevant if predicate(e)]
            pool.sort(key=lambda e: hashlib.sha256(
                (village + label + e["id"]).encode()).hexdigest())
            sample[village + " / " + label] = [e["id"] for e in pool[:5]]
    ids = {i for subset in sample.values() for i in subset}
    report = {"groups": len(entries), "tokens": sum(snapshot["totals"].values()),
              "variants": sum(len(e["variants"]) for e in entries),
              "provisional": sum(e["provisional"] for e in entries),
              "village_coverage": coverage, "sample_strata": sample,
              "quality": None, "quality_note": "Independent reference pairs required",
              "uncertainty": "Document support heuristic; no calibrated probability"}
    return report, [e for e in entries if e["id"] in ids]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("--reference", type=Path)
    a = p.parse_args()
    snapshot = json.loads(a.snapshot.read_text(encoding="utf-8-sig"))
    report, sample = summarize(snapshot)
    if a.reference:
        report["quality"] = evaluate(snapshot, json.loads(a.reference.read_text(encoding="utf-8")))
    for suffix, data in (("coverage", report), ("review-sample", sample)):
        target = a.snapshot.with_name(a.snapshot.stem + "-" + suffix + ".json")
        target.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("groups", "tokens", "variants", "provisional")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
