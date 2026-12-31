"""Build a local attributed Hungarian word bank from a Kaikki JSONL snapshot."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import quote

from csango_llm.data.uesz_wordbank import date_value

SOURCE = "https://kaikki.org/dictionary/Hungarian/kaikki.org-dictionary-Hungarian.jsonl"


def stable_id(*parts: object) -> str:
    data = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def convert(item: dict[str, Any], source_hash: str) -> dict[str, Any] | None:
    if item.get("lang_code") != "hu" or not isinstance(item.get("word"), str):
        return None
    word = unicodedata.normalize("NFC", item["word"].strip())
    if not word:
        return None
    number = item.get("etymology_number")
    etymology = item.get("etymology_text")
    # Separate homonyms conservatively when the source has no numbered etymology.
    discriminator = (str(number) if number is not None else
                     stable_id(etymology) if etymology else item.get("pos", "unknown"))
    key = stable_id("enwiktionary", word, discriminator)
    title = quote(word.replace(" ", "_"), safe="")
    source = {"url": f"https://en.wiktionary.org/wiki/{title}#Hungarian",
              "history_url": f"https://en.wiktionary.org/w/index.php?title={title}&action=history",
              "snapshot_url": SOURCE, "sha256": source_hash, "license": "CC-BY-SA-4.0",
              "attribution": "English Wiktionary contributors; extracted by Wiktextract/Kaikki"}
    senses = []
    for index, sense in enumerate(item.get("senses", [])):
        if not isinstance(sense, dict):
            continue
        senses.append({"id": stable_id(key, item.get("pos"), index, sense.get("glosses", [])),
                       "pos": item.get("pos"), "date": None})
    templates = item.get("etymology_templates", [])
    origin_map = {"inh": "inherited", "bor": "borrowing", "der": "derivation",
                  "com": "compound", "compound": "compound"}
    origins = {origin_map[t["name"]] for t in templates
               if isinstance(t, dict) and t.get("name") in origin_map}
    # A prose year is only a review candidate, never an accepted attestation.
    hint = re.search(r"\b(?:first attested|first recorded|first documented)\s+(?:in\s+)?"
                     r"([12]\d{3})\b", etymology or "", re.IGNORECASE)
    candidates = [date_value(int(hint[1]), "")] if hint else []
    return {"id": key, "headword": word, "language": "hu", "homonym": number,
            "headword_date": date_value(0, ""), "date_candidates": [],
            "senses": senses, "origin": next(iter(origins)) if len(origins) == 1 else None,
            "source": source, "confidence": "unreviewed",
            "quarantine_reasons": ["unverified_prose_date"] if hint else [],
            "review_date_candidates": candidates}


def build(source: Path, output: Path, database: Path) -> dict[str, Any]:
    start = time.monotonic()
    with source.open("rb") as stream:
        source_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if database.exists() or output.exists():
        raise FileExistsError("Use new output and database paths to avoid overwriting data")
    db = sqlite3.connect(database)
    db.execute("CREATE TABLE entries (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    total = skipped = duplicates = 0
    try:
        with source.open(encoding="utf-8") as stream, db:
            for line in stream:
                total += 1
                row = convert(json.loads(line), source_hash)
                if row is None:
                    skipped += 1
                    continue
                previous = db.execute("SELECT payload FROM entries WHERE id=?",
                                      (row["id"],)).fetchone()
                if previous:
                    duplicates += 1
                    old = json.loads(previous[0])
                    known = {s["id"] for s in old["senses"]}
                    old["senses"].extend(s for s in row["senses"] if s["id"] not in known)
                    db.execute("UPDATE entries SET payload=? WHERE id=?",
                               (json.dumps(old, ensure_ascii=False), row["id"]))
                else:
                    db.execute("INSERT INTO entries VALUES (?, ?)",
                               (row["id"], json.dumps(row, ensure_ascii=False)))
        count = senses = 0
        with output.open("x", encoding="utf-8") as stream:
            for (payload,) in db.execute("SELECT payload FROM entries ORDER BY id"):
                row = json.loads(payload)
                count += 1
                senses += len(row["senses"])
                stream.write(payload + "\n")
        return {"source_sha256": source_hash, "input_rows": total, "skipped": skipped,
                "merged_rows": duplicates, "headword_records": count, "senses": senses,
                "dated_records": 0, "unknown_dates": count,
                "seconds": time.monotonic() - start}
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    if any("artifacts" not in p.resolve().parts for p in (args.output, args.database)):
        parser.error("Outputs must be under ignored artifacts/")
    print(json.dumps(build(args.source, args.output, args.database)))


if __name__ == "__main__":
    main()
