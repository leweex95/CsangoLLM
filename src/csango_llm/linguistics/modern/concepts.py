"""Versioned, self-authored Hungarian concept inventory for terminology research."""

from __future__ import annotations

import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path

VERSION = "1"
DOMAINS = (
    "computing", "internet_ai", "healthcare", "education",
    "employment", "public_services", "transport", "household_urban",
)


def inventory() -> list[dict[str, str | int]]:
    from .concept_seed_v1 import SEED

    rows = []
    for domain in DOMAINS:
        for index, line in enumerate(SEED[domain].strip().splitlines(), 1):
            lemma, sense, context, *part = line.split("|")
            if len(part) > 1:
                raise ValueError("invalid seed row")
            rows.append({
                "schema_version": VERSION,
                "id": f"hu-{domain}-{index:03d}",
                "lemma": lemma,
                "sense": sense,
                "pos": part[0] if part else "noun",
                "domain": domain,
                "priority": index,
                "context": context,
                "lexicon_status": "unknown",
            })
    validate(rows)
    return rows


def validate(rows: list[dict[str, str | int]]) -> None:
    ids: set[str] = set()
    concepts: set[tuple[str, str, str]] = set()
    for row in rows:
        if set(row) != {
            "schema_version", "id", "lemma", "sense", "pos", "domain",
            "priority", "context", "lexicon_status",
        }:
            raise ValueError("unexpected concept fields")
        if row["schema_version"] != VERSION or row["domain"] not in DOMAINS:
            raise ValueError("invalid version or domain")
        if row["pos"] not in {"noun", "verb", "adjective"}:
            raise ValueError("invalid part of speech")
        if row["lexicon_status"] != "unknown":
            raise ValueError("no train-safe lexicon supplied")
        priority = row["priority"]
        if type(priority) is not int or priority < 1:
            raise ValueError("invalid priority")
        for key in ("id", "lemma", "sense", "context"):
            value = row[key]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"empty {key}")
            if unicodedata.normalize("NFC", value) != value:
                raise ValueError(f"non-NFC {key}")
        ident = str(row["id"])
        key = (str(row["lemma"]).casefold(), str(row["sense"]).casefold(), str(row["pos"]))
        if ident in ids or key in concepts:
            raise ValueError("duplicate concept")
        ids.add(ident)
        concepts.add(key)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--go-first", type=int, default=5, help="first N per domain")
    args = parser.parse_args()
    if not 1 <= args.go_first <= 25:
        parser.error("--go-first must be between 1 and 25")
    rows = inventory()
    args.output.mkdir(parents=True, exist_ok=False)
    for filename, subset in (
        ("modern_concepts.jsonl", rows),
        ("go_first.jsonl", [r for r in rows if int(r["priority"]) <= args.go_first]),
    ):
        with (args.output / filename).open("w", encoding="utf-8", newline="\n") as out:
            for row in subset:
                out.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    (args.output / "counts.json").write_text(
        json.dumps(dict(Counter(str(r["domain"]) for r in rows)), sort_keys=True) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
