"""Parse a bounded, manually transcribed TSV into raw lexicon records."""

import argparse
import csv
import hashlib
import json
import unicodedata
from pathlib import Path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_tsv(path: Path, source_id: str) -> tuple[list[dict], dict]:
    """Keep only explicitly labeled Szabófalva entries. Flag all for review."""
    data = path.read_bytes()
    rows = csv.DictReader(data.decode("utf-8-sig").splitlines(), delimiter="\t")
    fields = {"page", "place", "form", "gloss", "gloss_language", "confidence"}
    if not rows.fieldnames or set(rows.fieldnames) != fields:
        raise ValueError("Expected page, place, form, gloss, gloss_language, confidence columns")
    records: list[dict] = []
    seen: set[str] = set()
    rejected: dict[str, int] = {}
    total = 0
    for row in rows:
        total += 1
        reason = None
        if None in row or any(not (row.get(k) or "").strip() for k in fields):
            reason = "missing_field"
        elif row["place"] != "Szab.":
            reason = "outside_scope"
        elif not row["page"].isdigit() or row["confidence"] not in {"low", "medium", "high"}:
            reason = "invalid_metadata"
        if reason:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        locator = f"p.{row['page']}:{row['place']}"
        key = unicodedata.normalize("NFC", row["form"])
        if key in seen:
            rejected["duplicate_candidate"] = rejected.get("duplicate_candidate", 0) + 1
            continue
        seen.add(key)
        ident = digest(f"{source_id}\0{locator}\0{row['form']}".encode())[:20]
        annotation = json.dumps(
            {"place_label": row["place"], "gloss_language": row["gloss_language"],
             "confidence": row["confidence"], "original_form": row["form"]},
            ensure_ascii=False, sort_keys=True,
        )
        records.append({
            "id": f"{source_id}:{ident}", "schema_version": "1.0.0",
            "source_id": source_id, "source_locator": locator, "lineage": [],
            "rights_ref": source_id, "language": "hu", "dialect": "northern_csango",
            "settlement": "Szabófalva", "provenance_type": "unknown",
            "document_group": source_id, "speaker_group": None,
            "quality_status": "uncertain", "raw_form": key,
            "gloss": unicodedata.normalize("NFC", row["gloss"]),
            "annotation": unicodedata.normalize("NFC", annotation),
        })
    return records, {
        "parser_version": "1", "source_id": source_id, "input_sha256": digest(data),
        "rows": total, "candidates": len(records), "rejected": rejected,
        "accepted": 0, "review_required": len(records),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--source-id", required=True)
    args = parser.parse_args()
    records, manifest = parse_tsv(args.input, args.source_id)
    output = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    encoded = output.encode("utf-8")
    manifest["output_sha256"] = digest(encoded)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "raw_historical_lexicon.jsonl").write_bytes(encoded)
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
