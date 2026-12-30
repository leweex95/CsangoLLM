"""Generate explicitly hypothetical modern terminology from C04/C05 evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import unicodedata
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .concepts import validate
from .romanian import build as build_references

GENERATOR = "c07-descriptive-v1"


def canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            + "\n").encode("utf-8")


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def generate(
    concepts: Sequence[dict[str, Any]], references: Sequence[dict[str, Any]], *, limit: int = 500,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Produce contract-shaped proposals and a provenance sidecar, never attestations.

    No C06/B06 evidence is accepted here. Missing Romanian references stay
    unresolved. The Hungarian paraphrase is a hypothesis copied from C04's
    description, and the optional borrowing retains the unadapted Romanian form.
    """
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    validate(list(concepts))
    by_id = {r["concept_id"]: r for r in references}
    if len(by_id) != len(references) or len(by_id) != len(concepts):
        raise ValueError("C05 must cover each C04 concept exactly once")
    cache = [r["source"] for r in references if r.get("status") == "reference_candidate"]
    expected, _ = build_references(concepts, cache)
    if by_id != {r["concept_id"]: r for r in expected}:
        raise ValueError("C05 records differ from validated C04/cache join")
    rows, evidence = [], []
    domains: Counter[str] = Counter()
    proposed: Counter[str] = Counter()
    for concept in sorted(concepts, key=lambda c: c["id"])[:limit]:
        ident = concept["id"]
        ref = by_id[ident]
        source = ref["source"]
        forms: list[dict[str, str]] = []
        alternatives: list[dict[str, str]] = []
        seen: set[str] = set()

        options = []
        if source is not None:
            options.append((concept["sense"], "descriptive_paraphrase",
                            "C04 description used as a hypothetical paraphrase; "
                            "native usage unverified."))
            for form in [source["ro"], *source.get("variants", [])]:
                options.append((form, "romanian_borrowing",
                                "Unadapted Romanian reference form; borrowing and "
                                "pronunciation unverified."))
        for form, origin, rationale in options:
            value = unicodedata.normalize("NFC", form.strip())
            key = value.casefold()
            if key and key not in seen:
                seen.add(key)
                forms.append({"hu": concept["lemma"], "cs": value})
                alternatives.append({"form": value, "origin": origin, "rationale": rationale})
        status = "proposed" if forms else "unknown"
        rows.append({
            "id": "c07:" + ident, "schema_version": "1.0.0", "source_id": GENERATOR,
            "source_locator": "c04:" + ident, "lineage": [ident],
            "rights_ref": "c07-sidecar:" + ident, "language": "hu",
            "dialect": None, "settlement": None, "provenance_type": status,
            "document_group": None, "speaker_group": None, "quality_status": "unreviewed",
            "forms": forms, "lemma": concept["lemma"], "gloss": concept["sense"],
            "evidence_ids": [ident] + ([source["locator"]] if source else []),
            "concept_id": ident, "status": status,
        })
        evidence.append({
            "concept_id": ident, "generator": GENERATOR, "confidence": "low",
            "status": status, "alternatives": alternatives, "romanian_reference": source,
            "attestation": "none_available", "training_use": "not_cleared",
            "suffix_hypothesis": ("For a locative noun context, consider -ban/-ben on the final "
                                  "nominal element; vowel choice and acceptability need review."
                                  if forms and concept["pos"] == "noun" else None),
            "reason": ("No train-safe Northern attestation; all forms are hypothetical."
                       if forms else "No checked Romanian reference or train-safe Northern term."),
        })
        domains[concept["domain"]] += 1
        if forms:
            proposed[concept["domain"]] += 1
    audit = {"generator": GENERATOR, "concepts": len(rows), "proposed": sum(proposed.values()),
             "unknown": len(rows) - sum(proposed.values()), "attested": 0,
             "by_domain": {d: {"total": n, "proposed": proposed[d]}
                           for d, n in sorted(domains.items())}}
    return rows, evidence, audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("concepts", type=Path)
    parser.add_argument("references", type=Path)
    parser.add_argument("output", type=Path, help="new local research directory")
    parser.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()
    rows, evidence, audit = generate(_read(args.concepts), _read(args.references), limit=args.limit)
    args.output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, items in (("modern_candidates.jsonl", rows), ("provenance.jsonl", evidence)):
        data = b"".join(canonical(item) for item in items)
        (args.output / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    audit["sha256"] = hashes
    audit["input_sha256"] = {"concepts": hashlib.sha256(args.concepts.read_bytes()).hexdigest(),
                             "references": hashlib.sha256(args.references.read_bytes()).hexdigest()}
    (args.output / "coverage.json").write_bytes(canonical(audit))


if __name__ == "__main__":
    main()
