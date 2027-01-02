"""Score independent, exhaustive page annotations for the minimal profile."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fields(rows: list[dict[str, Any]]) -> dict[str, Counter]:
    words: Counter = Counter()
    dates: Counter = Counter()
    for row in rows:
        key = (row["page"], row["headword"], row.get("homonym"))
        words[key] += 1
        date = row.get("date")
        if date and date["status"] in ("documented", "estimated"):
            dates[(key, date["status"], date["year"], date["year_min"],
                   date["year_max"], date.get("qualifier"))] += 1
    return {"headword": words, "date": dates}


def score(predictions: list[dict[str, Any]], gold: list[dict[str, Any]]) -> dict[str, Any]:
    predicted, reference = fields(predictions), fields(gold)
    result = {}
    for field in predicted:
        tp = sum((predicted[field] & reference[field]).values())
        fp = sum((predicted[field] - reference[field]).values())
        fn = sum((reference[field] - predicted[field]).values())
        result[field] = {"tp": tp, "fp": fp, "fn": fn,
                         "precision": tp / (tp + fp) if tp + fp else None,
                         "recall": tp / (tp + fn) if tp + fn else None}
    return result


def gate(report: dict[str, Any], source_hash: str, pipeline_hash: str) -> bool:
    if (report.get("source_sha256") != source_hash
            or report.get("pipeline_sha256") != pipeline_hash
            or report.get("independent_review") is not True
            or report.get("exhaustive_pages") is not True
            or report.get("holdout") is not True
            or report.get("reviewed_pages", 0) < 10
            or report.get("reviewed_entries", 0) < 50):
        return False
    for field in ("headword", "date"):
        metric = report.get("metrics", {}).get(field, {})
        if metric.get("tp", 0) < 30:
            return False
        for key in ("precision", "recall"):
            value = metric.get(key)
            if not isinstance(value, int | float) or not 0.95 <= value <= 1:
                return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("gold", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from csango_llm.data.uesz_wordbank_run import pipeline_hash

    pipeline_sha = pipeline_hash()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    predictions = json.loads(args.predictions.read_text(encoding="utf-8"))
    gold = json.loads(args.gold.read_text(encoding="utf-8"))
    pages = set(manifest["pages"])
    gold_keys = [(r["page"], r["headword"], r.get("homonym")) for r in gold["rows"]]
    if (not pages or len(gold["rows"]) < 50
            or len(set(gold_keys)) != len(gold_keys)
            or manifest.get("predictions_sha256") != digest(args.predictions)
            or set(gold["reviewed_pages"]) != pages
            or gold["manifest_sha256"] != digest(args.manifest)
            or manifest["pipeline_sha256"] != pipeline_sha
            or any(r["page"] not in pages for r in predictions + gold["rows"])):
        parser.error("Audit page or hash mismatch")
    report = {"source_sha256": manifest["source_sha256"],
              "pipeline_sha256": pipeline_sha,
              "manifest_sha256": digest(args.manifest),
              "gold_sha256": digest(args.gold),
              "predictions_sha256": digest(args.predictions),
              "reviewed_pages": len(pages),
              "reviewed_entries": len(gold["rows"]),
              "independent_review": gold.get("independent_review") is True,
              "exhaustive_pages": gold.get("exhaustive_pages") is True,
              "holdout": manifest.get("holdout") is True,
              "metrics": score(predictions, gold["rows"])}
    report["pass"] = gate(report, report["source_sha256"], report["pipeline_sha256"])
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["metrics"]))


if __name__ == "__main__":
    main()
