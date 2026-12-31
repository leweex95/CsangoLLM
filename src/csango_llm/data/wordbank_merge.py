"""Group private source records by spelling while retaining lexical identities."""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
import unicodedata
from pathlib import Path
from typing import Any


def build(inputs: list[Path], output: Path, database: Path) -> dict[str, Any]:
    if output.exists() or database.exists():
        raise FileExistsError("Use new output and database paths")
    start = time.monotonic()
    db = sqlite3.connect(database)
    db.execute("CREATE TABLE records (id TEXT PRIMARY KEY, word TEXT, payload TEXT)")
    count = duplicates = 0
    try:
        with db:
            for path in inputs:
                with path.open(encoding="utf-8") as stream:
                    for line in stream:
                        if not line.strip():
                            continue
                        row = json.loads(line)
                        if row["language"] != "hu" or not row.get("source"):
                            raise ValueError("Hungarian records with provenance are required")
                        word = unicodedata.normalize("NFC", row["headword"].strip())
                        payload = json.dumps(row, ensure_ascii=False, sort_keys=True)
                        old = db.execute("SELECT payload FROM records WHERE id=?",
                                         (row["id"],)).fetchone()
                        if old:
                            if old[0] != payload:
                                raise ValueError("Conflicting records share an ID")
                            duplicates += 1
                            continue
                        db.execute("INSERT INTO records VALUES (?,?,?)", (row["id"], word, payload))
                        count += 1
        words = dated = estimated = senses = 0
        with output.open("x", encoding="utf-8") as stream:
            current = None
            group: list[dict[str, Any]] = []
            for word, payload in db.execute("SELECT word,payload FROM records ORDER BY word,id"):
                if current is not None and word != current:
                    stream.write(json.dumps({"headword": current, "language": "hu",
                                             "records": group}, ensure_ascii=False) + "\n")
                    words += 1
                    group = []
                current = word
                row = json.loads(payload)
                group.append(row)
                status = row["headword_date"]["status"]
                dated += status == "documented"
                estimated += status == "estimated"
                senses += len(row.get("senses", []))
            if current is not None:
                stream.write(json.dumps({"headword": current, "language": "hu",
                                         "records": group}, ensure_ascii=False) + "\n")
                words += 1
        return {"spellings": words, "lexical_records": count, "duplicates": duplicates,
                "senses": senses, "documented": dated, "estimated": estimated,
                "unknown": count - dated - estimated, "seconds": time.monotonic() - start}
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    if any("artifacts" not in p.resolve().parts for p in (args.output, args.database)):
        parser.error("Outputs must be under ignored artifacts/")
    print(json.dumps(build(args.input, args.output, args.database)))


if __name__ == "__main__":
    main()
