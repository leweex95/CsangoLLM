"""Extract Romanian translation templates from the Hungarian Wiktionary bulk dump."""

from __future__ import annotations

import argparse
import bz2
import hashlib
import json
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .romanian_bulk import LICENSE, digest, norm

DUMP_URL = (
    "https://dumps.wikimedia.org/huwiktionary/20261201/huwiktionary-20261201-pages-articles.xml.bz2"
)
HEAD = re.compile(r"\{\{(hunfn|huntni|hunmn|hunhsz|hunne|hun[^|{} ]*)[|}]")
TERM = re.compile(r"\{\{t[+-]?\|ro\|([^{}|\n]+)((?:\|[^{}\n]*)?)\}\}")
TOP = re.compile(r"\{\{trans-top(?:\|([^{}]*))?\}\}")
POS = {"hunfn": "noun", "huntni": "verb", "hunmn": "adj", "hunhsz": "adv"}


def extract_text(title: str, text: str, revision: str) -> list[dict[str, Any]]:
    """Only parse explicit Romanian templates within translation blocks."""
    rows = []
    pos = None
    in_block = False
    label = None
    block = 0
    for line in text.splitlines():
        head = HEAD.search(line)
        if head:
            pos = POS.get(head[1])
            in_block = False
        top = TOP.search(line)
        if top:
            in_block = pos is not None
            label = top[1] or None
            block += 1
        if "{{trans-bottom}}" in line:
            in_block = False
        if not in_block:
            continue
        for match in TERM.finditer(line):
            form = norm(match[1])
            if not form or any(c in form for c in "[]<>"):
                continue
            identity = hashlib.sha256(
                json.dumps([title, revision, block, form, match[2]], ensure_ascii=False).encode()
            ).hexdigest()
            sense_id = hashlib.sha256(
                json.dumps([title, revision, block], ensure_ascii=False).encode()
            ).hexdigest()
            rows.append(
                {
                    "id": identity,
                    "sense_id": sense_id,
                    "word": norm(title),
                    "pos": pos,
                    "label": label,
                    "ro": form,
                    "parameters": match[2],
                    "revision": revision,
                    "block": block,
                }
            )
    return rows


def import_dump(index: Path, dump: Path) -> dict[str, Any]:
    start = time.monotonic()
    sha = digest(dump)
    db = sqlite3.connect(index.resolve().as_uri() + "?mode=rw", uri=True)
    count = 0
    try:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='wikiszotar'").fetchone():
            raise ValueError("dump already imported; use a fresh index")
        db.execute("BEGIN")
        db.execute("CREATE TABLE wikiszotar(id TEXT PRIMARY KEY, word TEXT, pos TEXT, data TEXT)")
        with bz2.open(dump, "rb") as stream:
            parser = ET.iterparse(stream, events=("start", "end"))
            _, root = next(parser)
            for event, page in parser:
                if event != "end" or not page.tag.endswith("}page"):
                    continue
                ns = page.find("{*}ns")
                if ns is not None and ns.text == "0":
                    title = page.findtext("{*}title") or ""
                    revision = page.findtext("{*}revision/{*}id") or ""
                    text = page.findtext("{*}revision/{*}text") or ""
                    if revision and "{{trans-top" in text:
                        for row in extract_text(title, text, revision):
                            db.execute(
                                "INSERT OR IGNORE INTO wikiszotar VALUES (?,?,?,?)",
                                (
                                    row["id"],
                                    row["word"],
                                    row["pos"],
                                    json.dumps(row, ensure_ascii=False),
                                ),
                            )
                            count += 1
                root.remove(page)
        db.execute("CREATE INDEX wikiszotar_word ON wikiszotar(word, pos)")
        db.execute(
            "INSERT INTO source VALUES (?,?)",
            (
                "hu-wikiszotar",
                json.dumps(
                    {
                        "url": DUMP_URL,
                        "sha256": sha,
                        "license": LICENSE,
                        "credit": "Wikiszótár contributors",
                        "transformation": "translation template extraction",
                    }
                ),
            ),
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()
    return {"translation_rows": count, "dump_sha256": sha, "seconds": time.monotonic() - start}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("dump", type=Path)
    args = parser.parse_args()
    print(json.dumps(import_dump(args.index, args.dump), sort_keys=True))


if __name__ == "__main__":
    main()
