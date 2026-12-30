"""Build Romanian candidates from a bounded, manually checked reference cache."""

from __future__ import annotations

import argparse
import hashlib
import json
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
SOURCE = "hu-wiktionary"


def _clean(value: object) -> bool:
    return (
        isinstance(value, str) and bool(value.strip())
        and value == value.strip() and unicodedata.normalize("NFC", value) == value
    )


def build(
    concepts: Sequence[Mapping[str, Any]], cache: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Join a checked local cache to C04 concepts. Unmatched concepts remain unknown."""
    indexed = {c["id"]: c for c in concepts}
    if len(indexed) != len(concepts):
        raise ValueError("duplicate concept ID")
    matches: dict[str, Mapping[str, Any]] = {}
    for row in cache:
        ident = row.get("concept_id")
        if not isinstance(ident, str) or ident not in indexed or ident in matches:
            raise ValueError("unknown or duplicate cached concept")
        concept = indexed[ident]
        if any(row.get(k) != concept[k] for k in ("lemma", "sense", "pos")):
            raise ValueError("stale cache concept")
        fields = (
            "ro", "source_id", "locator", "license_url", "attribution",
            "method", "confidence", "checked_on", "review_note",
        )
        if not all(_clean(row.get(k)) for k in fields):
            raise ValueError("missing or non-NFC reference metadata")
        url = urlsplit(row["locator"])
        if (
            row["source_id"] != SOURCE or row["license_url"] != LICENSE
            or url.scheme != "https" or url.netloc != "hu.wiktionary.org"
            or not url.path.startswith("/wiki/")
            or unquote(url.path[6:]).replace("_", " ") != concept["lemma"]
            or url.query or url.fragment
            or row["method"] != "manual_reference_lookup"
            or row["confidence"] not in {"low", "medium"}
        ):
            raise ValueError("unapproved source or method")
        variants = row.get("variants", [])
        if not isinstance(variants, list) or not all(_clean(v) for v in variants):
            raise ValueError("invalid variants")
        forms = [row["ro"], *variants]
        if len(set(forms)) != len(forms) or any(set(v) & set("şţŞŢ") for v in forms):
            raise ValueError("duplicate or nonstandard Romanian spelling")
        matches[ident] = row
    output = []
    for ident, concept in sorted(indexed.items()):
        row = matches.get(ident)
        output.append({
            "schema_version": "1.0.0", "concept_id": ident,
            "lemma": concept["lemma"], "sense": concept["sense"], "pos": concept["pos"],
            "domain": concept["domain"],
            "status": "reference_candidate" if row else "unknown",
            "ro": row["ro"] if row else None, "variants": row.get("variants", []) if row else [],
            "source": dict(row) if row else None,
        })
    coverage = Counter(c["domain"] for c in concepts)
    found = Counter(indexed[k]["domain"] for k in matches)
    audit = {
        "concepts": len(output), "reference_candidates": len(matches),
        "unknown": len(output) - len(matches),
        "by_domain": {
            domain: {"total": count, "reference_candidates": found[domain]}
            for domain, count in sorted(coverage.items())
        },
    }
    return output, audit


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("concepts", type=Path, help="C04 JSONL, optionally go-first")
    parser.add_argument("cache", type=Path, help="manually checked reference JSONL")
    parser.add_argument("output", type=Path, help="new local directory")
    args = parser.parse_args()
    rows, audit = build(_read(args.concepts), _read(args.cache))
    args.output.mkdir(parents=True, exist_ok=False)
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    (args.output / "romanian_equivalents.jsonl").write_bytes(data)
    audit["sha256"] = hashlib.sha256(data).hexdigest()
    (args.output / "coverage.json").write_text(
        json.dumps(audit, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
