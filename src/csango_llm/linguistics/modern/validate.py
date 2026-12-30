"""Gate C07 hypotheses for explicitly authorized synthetic generation."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from contracts.validate import check

from .candidates import canonical, generate

VERSION = "c08-gate-v1"


def fingerprint(candidate: Mapping[str, Any], provenance: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical({"candidate": candidate, "provenance": provenance})).hexdigest()


def _index(rows: Sequence[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    result = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"missing or duplicate {key}")
        result[value] = row
    return result


def _dated(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def sample_ids(rows: Sequence[dict[str, Any]], concepts: Mapping[str, dict[str, Any]],
               size: int = 30) -> list[str]:
    """Round-robin domains, prioritizing proposals within each domain."""
    buckets: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        buckets[concepts[row["concept_id"]]["domain"]].append(row["concept_id"])
    statuses = {r["concept_id"]: r["status"] for r in rows}
    for bucket in buckets.values():
        bucket.sort(key=lambda i: (
            statuses[i] != "proposed", hashlib.sha256(i.encode()).hexdigest()
        ))
    selected = []
    while buckets and len(selected) < size:
        for domain in sorted(list(buckets)):
            if len(selected) >= size:
                break
            selected.append(buckets[domain].pop(0))
            if not buckets[domain]:
                del buckets[domain]
    return selected


def screen(concepts: Sequence[dict[str, Any]], references: Sequence[dict[str, Any]],
           candidates: Sequence[dict[str, Any]], provenance: Sequence[dict[str, Any]], *,
           reviews: Sequence[dict[str, Any]] = (),
           sample_notes: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    """Rebuild C07 evidence and allow only specifically reviewed proposed forms.

    Screening and review are external assertions, not judgments made by this
    program. Training and public distribution are never authorized.
    """
    expected, expected_prov, _ = generate(concepts, references)
    exp = _index(expected, "concept_id")
    ep = _index(expected_prov, "concept_id")
    actual = _index(candidates, "concept_id")
    prov = _index(provenance, "concept_id")
    decisions = _index(reviews, "concept_id")
    notes = _index(sample_notes, "concept_id")
    if (set(actual) | set(prov) | set(decisions)) - set(exp):
        raise ValueError("unknown concept in C07 or review")
    ci = _index(concepts, "id")
    sample = sample_ids(expected, ci)
    if set(notes) - set(sample):
        raise ValueError("note outside deterministic sample")
    accepted, accepted_prov, rejected = [], [], []
    eligible_by_domain: Counter[str] = Counter()
    screening_modes: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    for ident in sorted(exp):
        row, side = actual.get(ident), prov.get(ident)
        reason = None
        if row is None or side is None:
            reason = "missing_candidate_or_provenance"
        elif check("modern_lexicon", row):
            reason = "invalid_schema"
        elif row != exp[ident] or side != ep[ident]:
            reason = "c07_evidence_mismatch"
        elif row["status"] != "proposed" or not row["forms"]:
            reason = "unresolved"
        else:
            ref = side.get("romanian_reference")
            if (not ref or not ref.get("attribution") or not ref.get("license_url")
                    or not ref.get("locator") or not _dated(ref.get("checked_on"))):
                reason = "missing_source_rights"
            review = decisions.get(ident)
            if reason is None and not review:
                reason = "plausibility_screen_required"
            elif reason is None and review:
                forms = {f["cs"] for f in row["forms"]}
                if (review.get("digest") != fingerprint(row, side)
                        or review.get("form") not in forms):
                    reason = "review_mismatch"
                elif (review.get("reviewer_kind") not in {"linguist", "assistant_screen"}
                      or review.get("decision") != "plausible"
                      or review.get("semantic_check") != "aligned"
                      or review.get("spelling_check") != "checked"
                      or not review.get("review_reference")
                      or not _dated(review.get("reviewed_on"))):
                    reason = "plausibility_screen_required"
                elif (review["reviewer_kind"] == "assistant_screen"
                      and notes.get(ident, {}).get("assessment") in {"ambiguous", "unresolved"}):
                    reason = "unresolved_screen_disagreement"
                elif (review.get("synthetic_use") != "allowed"
                      or not review.get("rights_reference")
                      or not _dated(review.get("rights_date"))):
                    reason = "synthetic_rights_required"
                else:
                    selected = [f for f in row["forms"] if f["cs"] == review["form"]]
                    origin = next(a["origin"] for a in side["alternatives"]
                                  if a["form"] == review["form"])
                    accepted.append({**row, "forms": selected})
                    mode = ("human_reviewed" if review["reviewer_kind"] == "linguist"
                            else "automatically_screened")
                    accepted_prov.append({**side, "gate_review": dict(review), "screening": mode,
                                          "selected_origin": origin})
                    screening_modes[mode] += 1
                    eligible_by_domain[ci[ident]["domain"]] += 1
        if reason:
            reasons[reason] += 1
            rejected.append({"concept_id": ident, "reason": reason})
    reject_map = {r["concept_id"]: r["reason"] for r in rejected}
    sample_audit = []
    for ident in sample:
        note = notes.get(ident)
        if note and (note.get("reviewer_kind") != "assistant_screen"
                     or note.get("assessment") not in {"no_obvious_mismatch", "ambiguous",
                                                       "unresolved"}
                     or not note.get("note")):
            raise ValueError("invalid sample note")
        sample_audit.append({"concept_id": ident, "domain": ci[ident]["domain"],
                             "gate_reason": reject_map.get(ident, "eligible"),
                             "screen_note": note, "native_review": False})
    totals = Counter(c["domain"] for c in concepts)
    source_terms = sorted({
        (ref["source_id"], ref["license_url"], ref["attribution"])
        for side in expected_prov
        if (ref := side.get("romanian_reference"))
    })
    manifest = {"version": VERSION, "status": "partial" if accepted else "blocked",
                "concepts": len(exp), "eligible": len(accepted), "rejected": len(rejected),
                "reasons": dict(sorted(reasons.items())), "sample_count": len(sample_audit),
                "sample_assessed": len(notes), "native_review": False,
                "screening_modes": dict(sorted(screening_modes.items())),
                "sample_assessments": dict(sorted(Counter(
                    n["assessment"] for n in notes.values()).items())),
                "source_terms": [{"source_id": s, "license_url": license_url, "attribution": a}
                                 for s, license_url, a in source_terms],
                "training_clearance": False, "publication_clearance": False,
                "by_domain": {d: {"total": n, "eligible": eligible_by_domain[d]}
                              for d, n in sorted(totals.items())}}
    return {"accepted": accepted, "provenance": accepted_prov, "rejected": rejected,
            "sample_audit": sample_audit, "manifest": manifest}


def _read(path: Path | None) -> list[dict[str, Any]]:
    return ([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip()] if path else [])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("concepts", "references", "candidates", "provenance", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--sample-notes", type=Path)
    args = parser.parse_args()
    result = screen(*(_read(getattr(args, name)) for name in
                      ("concepts", "references", "candidates", "provenance")),
                    reviews=_read(args.reviews), sample_notes=_read(args.sample_notes))
    args.output.mkdir(parents=True, exist_ok=False)
    files = {"candidate_rejections.jsonl": result["rejected"],
             "sample_audit.jsonl": result["sample_audit"]}
    if result["accepted"]:
        files["modern_lexicon.jsonl"] = result["accepted"]
        files["modern_lexicon_provenance.jsonl"] = result["provenance"]
    hashes = {}
    for name, rows in files.items():
        data = b"".join(canonical(row) for row in rows)
        (args.output / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    manifest = {**result["manifest"], "sha256": hashes,
                "input_sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest()
                                 for name in ("concepts", "references", "candidates", "provenance",
                                              "reviews", "sample_notes")
                                 if (path := getattr(args, name)) is not None}}
    (args.output / "modern_lexicon_manifest.json").write_bytes(canonical(manifest))


if __name__ == "__main__":
    main()
