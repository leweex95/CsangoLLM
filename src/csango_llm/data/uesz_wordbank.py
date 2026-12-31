"""Private minimal word-bank projection of ÚESz v7 evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any


def date_value(year: int, qualifier: str, ambiguous: bool = False) -> dict[str, Any]:
    """Bounds are inclusive anchors. Approximation has no invented interval."""
    q = qualifier.strip().rstrip(".")
    result: dict[str, Any] = dict(status="unknown", year=None, year_min=None,
                                 year_max=None, qualifier=qualifier or None)
    if ambiguous or not 1000 <= year <= 2099 or q not in ("", "e", "u", "k"):
        return result
    result.update(status="estimated" if q else "documented", year=year)
    if q == "e":
        result["year_max"] = year
    elif q == "u":
        result["year_min"] = year
    elif not q:
        result.update(year_min=year, year_max=year)
    return result


def project(record: dict[str, Any]) -> dict[str, Any]:
    heading = unicodedata.normalize("NFC", record["headword_raw"].strip())
    homonym = re.search(r"([0-9¹²³⁴⁵⁶⁷⁸⁹]+)$", heading)
    word = heading[:homonym.start()].rstrip() if homonym else heading
    items = record.get("attestations", [])
    reasons = list(record.get("quarantine_reasons", []))
    dates = [date_value(a["year"], a.get("qualifier_raw", ""), a.get("ambiguous", False))
             for a in items]
    if any(d["status"] == "unknown" for d in dates):
        reasons.append("unresolved_attestation_date")
    # A before/after anchor cannot reliably be ordered against another date.
    # Keep every candidate and suppress a single earliest value when order is unclear.
    first = None
    if dates and not reasons:
        ordered = sorted(dates, key=lambda d: d["year"])
        candidate = ordered[0]
        if len(ordered) == 1 or (
            candidate["year_max"] is not None
            and all(d["year_min"] is not None and candidate["year_max"] <= d["year_min"]
                    for d in ordered[1:])
        ):
            first = candidate
        else:
            reasons.append("uncertain_date_order")
    if not word:
        reasons.append("empty_headword")
    locator = {"url": record["source_url"], "sha256": record["source_sha256"],
               "page_start": record["page_start"], "page_end": record["page_end"],
               "entry_id": record["id"]}
    senses = []
    for sense in record.get("senses", []):
        # Only a leading date belongs to this sense. Never inherit headword dates.
        match = re.match(r"\s*(\d{3,4})(\s*(?:[eku]\.))?(?=\s)", sense["evidence_raw"])
        sd = date_value(int(match[1]), (match[2] or "").strip()) if match else None
        if sd and sd["status"] == "unknown":
            sd = None
        senses.append({"number": sense.get("number"), "date": sd})
    return {
        "id": record["id"], "headword": word, "language": "hu",
        "homonym": homonym[1] if homonym else None,
        "headword_date": first or date_value(0, ""),
        "date_candidates": dates, "senses": senses,
        "origin": record.get("inferred", {}).get("origin_class"),
        "source": locator, "confidence": "low" if reasons else "unreviewed",
        "quarantine_reasons": sorted(set(reasons)),
    }


def deduplicate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove repeated source entries without merging distinct homonyms."""
    seen: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row["id"]
        if key in seen and seen[key] != row:
            raise ValueError(f"Conflicting source entry {key}")
        seen[key] = row
    return list(seen.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local v7 parsed JSONL")
    parser.add_argument("output", type=Path, help="Private output JSONL under artifacts/")
    args = parser.parse_args()
    if "artifacts" not in args.output.resolve().parts:
        parser.error("Output must be in ignored artifacts/")
    start = time.monotonic()
    with args.input.open(encoding="utf-8") as stream:
        rows = deduplicate([project(json.loads(line)) for line in stream if line.strip()])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"records": len(rows),
                      "senses": sum(len(r["senses"]) for r in rows),
                      "dated": sum(r["headword_date"]["status"] != "unknown" for r in rows),
                      "quarantined": sum(bool(r["quarantine_reasons"]) for r in rows),
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "seconds": time.monotonic() - start}))


if __name__ == "__main__":
    main()
