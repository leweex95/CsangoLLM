"""Audit explicitly reviewed Romanian loanword claims against train-safe lexicon evidence."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.augmentation.quality.screen import _rights
from csango_llm.data.splits.partition import check_descendants

Row = Mapping[str, Any]
CLASSIFICATIONS = {"loanword", "likely_loanword", "code_switch", "uncertain", "lookalike"}
NORTHERN = {"Northern Csángó", "Northern Csango"}


def audit(records: Sequence[Row], claims: Sequence[Row], *, assignments: Sequence[Row],
          ancestry: Mapping[str, Sequence[str]], registry: Mapping[str, Row],
          dictionary_clearances: Mapping[str, str] | None = None
          ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Accept only explicit high confidence reviewed claims with traceable evidence."""
    index = {r["id"]: r for r in records}
    if len(index) != len(records) or len({a["id"] for a in assignments}) != len(assignments):
        raise ValueError("duplicate record or assignment")
    accepted = []
    counts: Counter[str] = Counter()
    seen = set()
    for claim in claims:
        ident = claim.get("record_id")
        row = index.get(ident) if isinstance(ident, str) else None
        classification = claim.get("classification")
        if classification not in CLASSIFICATIONS:
            raise ValueError("unknown classification")
        counts[classification] += 1
        if not row or check("attested_lexicon", dict(row)):
            raise ValueError("invalid lexicon record")
        if (row["provenance_type"] != "attested" or row["quality_status"] != "accepted"
                or row["dialect"] not in NORTHERN or not row["settlement"]):
            raise ValueError("Northern attestation required")
        if not _rights(row, registry):
            raise PermissionError("storage or training rights unverified")
        if claim.get("kind") == "corpus":
            if not row["evidence_ids"] or check_descendants(
                ancestry, assignments, row["evidence_ids"]):
                raise PermissionError("evidence is not train-only")
        elif claim.get("kind") == "dictionary":
            if not (dictionary_clearances or {}).get(row["source_id"]):
                raise PermissionError("dictionary overlap clearance required")
        else:
            raise ValueError("unknown evidence kind")
        fields = ("form", "romanian", "sense", "citation", "review_ref", "confidence",
                  "adaptation", "note")
        if any(not isinstance(claim.get(k), str) or not claim[k].strip() for k in fields):
            raise ValueError("missing claim evidence")
        if claim["form"] not in {f["cs"] for f in row["forms"]}:
            raise ValueError("form differs from attestation")
        if claim["confidence"] not in {"high", "medium", "low"} or claim["adaptation"] not in {
            "observed", "unmodified", "unknown"
        }:
            raise ValueError("invalid confidence or adaptation")
        key = (ident, claim["form"], claim["romanian"], claim["sense"])
        if key in seen:
            raise ValueError("duplicate claim")
        seen.add(key)
        if classification != "loanword" or claim["confidence"] != "high":
            continue
        accepted.append({
            **{k: claim[k] for k in fields}, "record_id": ident,
            "source_id": row["source_id"], "source_locator": row["source_locator"],
            "settlement": row["settlement"], "rights_ref": row["rights_ref"],
            "evidence_ids": list(row["evidence_ids"]), "classification": classification,
            "kind": claim["kind"], "dictionary_clearance": (
                (dictionary_clearances or {}).get(row["source_id"])
                if claim["kind"] == "dictionary" else None
            ),
        })
    accepted.sort(key=lambda r: (r["record_id"], r["form"], r["romanian"], r["sense"]))
    return accepted, {"claims": len(claims), "classifications": dict(sorted(counts.items())),
                      "accepted": len(accepted),
                      "adaptation": dict(Counter(r["adaptation"] for r in accepted)),
                      "limitations": "Reviewed claims only. Observations establish no sound laws."}


def write_bundle(output: Path, rows: Sequence[Row], audit_report: Row) -> None:
    """Write a new local research bundle. Caller controls authorized storage."""
    output.mkdir(parents=True, exist_ok=False)
    data = b"".join((json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n").encode()
                    for r in rows)
    (output / "loanword_evidence.jsonl").write_bytes(data)
    report = dict(audit_report) | {"sha256": hashlib.sha256(data).hexdigest()}
    (output / "audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                      encoding="utf-8")
