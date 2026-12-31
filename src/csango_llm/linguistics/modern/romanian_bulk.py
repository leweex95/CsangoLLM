"""Local Kaikki sense index and conservative Hungarian–Romanian inventory joins."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import time
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

BASE = "https://kaikki.org/dictionary"
URLS = {
    lang: f"{BASE}/{name}/kaikki.org-dictionary-{name}.jsonl"
    for lang, name in (("hu", "Hungarian"), ("ro", "Romanian"))
}
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
VERSION = "2"


def norm(value: str) -> str:
    return unicodedata.normalize("NFC", value.strip())


def gloss_key(value: str) -> str:
    return norm(value).casefold().removesuffix(".")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def acquire(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for lang, url in URLS.items():
        dest = directory / f"{lang}.jsonl"
        if dest.exists():
            raise FileExistsError(dest)
        temporary = dest.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
        temporary.replace(dest)


def senses(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Keep lexical senses, retaining raw glosses and labels for later review."""
    result = []
    for ordinal, sense in enumerate(entry.get("senses", [])):
        if "form-of" in sense.get("tags", []) or sense.get("form_of"):
            continue
        glosses = sense.get("glosses", [])
        if not glosses or not isinstance(glosses[-1], str):
            continue
        result.append(
            {
                "ordinal": ordinal,
                "source_sense_id": sense.get("id"),
                "glosses": glosses,
                "tags": sense.get("tags", []),
                "translations": sense.get("translations", []),
            }
        )
    return result


def make_index(hu: Path, ro: Path, dest: Path) -> dict[str, Any]:
    if dest.exists():
        raise FileExistsError(dest)
    temporary = dest.with_suffix(dest.suffix + ".tmp")
    if temporary.exists():
        raise FileExistsError(temporary)
    start = time.monotonic()
    db = sqlite3.connect(temporary)
    counts: dict[str, Any] = {}
    try:
        db.executescript("""
        CREATE TABLE sense(id TEXT PRIMARY KEY, lang TEXT, word TEXT, folded TEXT,
          pos TEXT, gloss TEXT, homonym TEXT, metadata TEXT);
        CREATE TABLE translation(sense_id TEXT, form TEXT, scope TEXT);
        CREATE TABLE source(lang TEXT PRIMARY KEY, metadata TEXT);
        """)
        for lang, path in (("hu", hu), ("ro", ro)):
            sha = digest(path)
            count = Counter()
            with path.open(encoding="utf-8") as stream:
                for line_no, line in enumerate(stream, 1):
                    entry = json.loads(line)
                    if entry.get("lang_code") != lang or not entry.get("word"):
                        count["skipped"] += 1
                        continue
                    word = norm(entry["word"])
                    count["entries"] += 1
                    for sense in senses(entry):
                        sid = hashlib.sha256(
                            f"{sha}:{line_no}:{sense['ordinal']}".encode()
                        ).hexdigest()
                        gloss = sense["glosses"][-1]
                        meta = {
                            "source_sense_id": sense["source_sense_id"],
                            "glosses": sense["glosses"],
                            "tags": sense["tags"],
                            "line": line_no,
                            "ordinal": sense["ordinal"],
                        }
                        homonym = str(entry.get("etymology_number", ""))
                        db.execute(
                            "INSERT INTO sense VALUES (?,?,?,?,?,?,?,?)",
                            (
                                sid,
                                lang,
                                word,
                                word.casefold(),
                                entry.get("pos", ""),
                                gloss_key(gloss),
                                homonym,
                                json.dumps(meta, ensure_ascii=False),
                            ),
                        )
                        translations = [(t, "sense") for t in sense["translations"]]
                        translations += [(t, "entry") for t in entry.get("translations", [])]
                        for t, scope in translations:
                            if t.get("lang_code") != "ro" or not isinstance(t.get("word"), str):
                                continue
                            label = t.get("sense", "")
                            if scope == "entry" and label and gloss_key(label) == gloss_key(gloss):
                                scope = "matched_label"
                            elif scope == "entry":
                                scope = "unscoped"
                            db.execute(
                                "INSERT INTO translation VALUES (?,?,?)",
                                (sid, norm(t["word"]), scope),
                            )
                        count["senses"] += 1
            counts[lang] = dict(count)
            metadata = {
                "url": URLS[lang],
                "sha256": sha,
                "license": LICENSE,
                "credit": "Wiktionary contributors via Kaikki/Wiktextract",
                "history": f"https://en.wiktionary.org/wiki/{lang}:",
                "transformation": "selected lexical senses and translations",
            }
            db.execute("INSERT INTO source VALUES (?,?)", (lang, json.dumps(metadata)))
            db.commit()
        db.executescript("""
        CREATE INDEX word_idx ON sense(lang, word, pos);
        CREATE INDEX fold_idx ON sense(lang, folded, pos);
        CREATE INDEX gloss_idx ON sense(lang, pos, gloss);
        CREATE INDEX trans_idx ON translation(sense_id);
        """)
        db.commit()
    finally:
        db.close()
    temporary.replace(dest)
    return {"version": VERSION, "counts": counts, "seconds": time.monotonic() - start}


def inventory_units(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Accept C01 records or C04/C02-style explicit sense rows. No date filtering."""
    if "records" in row:
        if row.get("language") != "hu":
            raise ValueError("inventory group must be Hungarian")
        return [
            unit
            for record in row["records"]
            for unit in inventory_units({**record, "headword_raw": row["headword"]})
        ]
    ident = row["id"]
    if "headword_raw" in row:
        word = row["headword_raw"]
        homonym = row.get("homonym_raw")
        # Strip only a suffix explicitly identified by the upstream parser.
        if homonym and word.endswith(str(homonym)):
            word = word[: -len(str(homonym))].strip()
        raw = row.get("senses") or [{"number": None, "evidence_raw": None}]
        return [
            {
                "id": s.get("id") or f"{ident}#sense-{s.get('number')}",
                "entry_id": ident,
                "lemma": word,
                "homonym": homonym,
                "sense": s.get("evidence_raw"),
                "pos": row.get("pos"),
                "headword_date": row.get("headword_date"),
                "sense_date": s.get("date"),
                "quarantine_reasons": row.get("quarantine_reasons", []),
            }
            for s in raw
        ]
    return [
        {
            "id": ident,
            "entry_id": ident,
            "lemma": row["lemma"],
            "homonym": row.get("homonym"),
            "sense": row.get("sense"),
            "pos": row.get("pos"),
        }
    ]


def join_unit(
    db: sqlite3.Connection, unit: dict[str, Any], reviewed: dict[str, dict[str, str]]
) -> dict[str, Any]:
    word = norm(unit["lemma"])
    db.row_factory = sqlite3.Row
    matches = db.execute(
        "SELECT * FROM sense WHERE lang='hu' AND word=? ORDER BY id", (word,)
    ).fetchall()
    pos = unit.get("pos")
    if pos:
        pos = {"adjective": "adj", "adverb": "adv"}.get(pos, pos)
        matches = [r for r in matches if r["pos"] == pos]
    selected = reviewed.get(unit["id"])
    if selected and selected.get("hu_sense_id") and selected.get("wikt_sense_id"):
        raise ValueError("select one source sense per review link")
    if selected and selected.get("hu_sense_id"):
        matches = [r for r in matches if r["id"] == selected["hu_sense_id"]]
        if len(matches) != 1 or not selected.get("review_ref"):
            raise ValueError("invalid reviewed sense link")
    elif selected and not selected.get("wikt_sense_id"):
        raise ValueError("invalid reviewed sense link")
    if selected and not selected.get("review_ref"):
        raise ValueError("review reference required")
    candidates = []
    has_wikt = db.execute("SELECT 1 FROM sqlite_master WHERE name='wikiszotar'").fetchone()
    if selected and selected.get("wikt_sense_id") and not has_wikt:
        raise ValueError("Wikiszótár index missing")
    if has_wikt:
        rows = db.execute(
            "SELECT id, data FROM wikiszotar WHERE word=? ORDER BY id", (word,)
        ).fetchall()
        for r in rows:
            data = json.loads(r["data"])
            if pos and data["pos"] != pos:
                continue
            sense_id = (
                data.get("sense_id")
                or hashlib.sha256(
                    json.dumps(
                        [data["word"], data["revision"], data["block"]], ensure_ascii=False
                    ).encode()
                ).hexdigest()
            )
            candidates.append(
                {
                    "ro": data["ro"],
                    "method": "documented",
                    "wikt_sense_id": sense_id,
                    "label": data["label"],
                    "confidence": "source",
                    "pos": data["pos"],
                    "parameters": data["parameters"],
                    "source_id": "hu-wikiszotar",
                    "revision": data["revision"],
                    "locator": "https://hu.wiktionary.org/w/index.php?oldid=" + data["revision"],
                }
            )
    for r in matches:
        direct = db.execute(
            "SELECT form, scope FROM translation WHERE sense_id=? ORDER BY form, scope", (r["id"],)
        ).fetchall()
        for t in direct:
            candidates.append(
                {
                    "ro": t["form"],
                    "method": "documented" if t["scope"] != "unscoped" else "ambiguous",
                    "hu_sense_id": r["id"],
                    "hu_gloss": r["gloss"],
                    "pos": r["pos"],
                    "homonym": r["homonym"],
                    "scope": t["scope"],
                    "confidence": "source",
                    "locator": "https://en.wiktionary.org/wiki/" + word.replace(" ", "_"),
                }
            )
        # English gloss equality is a retrieval heuristic, never a documented translation.
        pivot = db.execute(
            "SELECT id, word, homonym, metadata FROM sense WHERE lang='ro' AND pos=? "
            "AND gloss=? ORDER BY word, id",
            (r["pos"], r["gloss"]),
        ).fetchall()
        for p in pivot:
            candidates.append(
                {
                    "ro": p["word"],
                    "method": "inferred",
                    "hu_sense_id": r["id"],
                    "hu_gloss": r["gloss"],
                    "pos": r["pos"],
                    "homonym": r["homonym"],
                    "ro_homonym": p["homonym"],
                    "ro_sense": json.loads(p["metadata"]),
                    "ro_sense_id": p["id"],
                    "pivot": r["gloss"],
                    "confidence": "low",
                    "locator": "https://en.wiktionary.org/wiki/" + word.replace(" ", "_"),
                    "ro_locator": "https://en.wiktionary.org/wiki/" + p["word"].replace(" ", "_"),
                }
            )
    if selected and selected.get("wikt_sense_id"):
        candidates = [c for c in candidates if c.get("wikt_sense_id") == selected["wikt_sense_id"]]
        if not candidates:
            raise ValueError("invalid Wikiszótár sense link")
    elif selected and selected.get("hu_sense_id"):
        candidates = [c for c in candidates if c.get("hu_sense_id") == selected["hu_sense_id"]]
    auto = False
    if not selected and pos and isinstance(unit.get("sense"), str):
        key = gloss_key(unit["sense"])
        scoped = [
            c
            for c in candidates
            if key
            and (
                c.get("hu_gloss") == key
                or isinstance(c.get("label"), str)
                and gloss_key(c["label"]) == key
            )
        ]
        identities = {c.get("hu_sense_id") or c.get("wikt_sense_id") for c in scoped}
        if len(identities) == 1:
            candidates = scoped
            auto = True
    forms = {(c["ro"], c.get("hu_sense_id"), c.get("wikt_sense_id")) for c in candidates}
    if not candidates:
        status = "missing"
    elif (not selected and not auto) or any(c["method"] == "ambiguous" for c in candidates):
        status = "ambiguous"
    elif (
        len(forms) > 1
        and not (selected and selected.get("wikt_sense_id"))
        and not any(c["method"] == "documented" for c in candidates)
    ):
        status = "ambiguous"
    elif auto:
        status = "inferred"
    elif any(c["method"] == "documented" for c in candidates):
        status = "documented"
    else:
        status = "inferred"
    return {
        **unit,
        "status": status,
        "candidates": candidates,
        "review_ref": selected.get("review_ref") if selected else None,
        "license": LICENSE,
        "schema_version": VERSION,
    }


def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def join(
    index: Path, bank: Path, output: Path, links: Path | None = None, previous: Path | None = None
) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(output)
    reviewed = {}
    if links:
        for link in read_jsonl(links):
            if link["id"] in reviewed:
                raise ValueError("duplicate reviewed link")
            reviewed[link["id"]] = link
    start = time.monotonic()
    index_sha = digest(index)
    cached = {}
    if previous:
        receipt = json.loads(
            previous.with_suffix(previous.suffix + ".receipt.json").read_text(encoding="utf-8")
        )
        if (
            receipt["version"] != VERSION
            or receipt["index_sha256"] != index_sha
            or receipt["sha256"] != digest(previous)
        ):
            raise ValueError("previous output or index does not match receipt")
        for item in read_jsonl(previous):
            if item["id"] in cached:
                raise ValueError("duplicate cached sense")
            cached[item["id"]] = item
    totals: Counter[str] = Counter()
    heads: set[str] = set()
    covered: set[str] = set()
    ids: set[str] = set()
    db = sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as out:
            for row in read_jsonl(bank):
                for unit in inventory_units(row):
                    if unit["id"] in ids:
                        raise ValueError("duplicate inventory sense")
                    ids.add(unit["id"])
                    signature = hashlib.sha256(
                        json.dumps(
                            [unit, reviewed.get(unit["id"])], ensure_ascii=False, sort_keys=True
                        ).encode()
                    ).hexdigest()
                    old = cached.get(unit["id"])
                    if old and old.get("input_hash") == signature:
                        result = old
                        totals["reused"] += 1
                    else:
                        result = join_unit(db, unit, reviewed)
                        result["input_hash"] = signature
                    key = norm(unit["lemma"])
                    heads.add(key)
                    if result["candidates"]:
                        covered.add(key)
                    totals[result["status"]] += 1
                    out.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
        if set(reviewed) - ids:
            raise ValueError("stale reviewed links")
        temporary.replace(output)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    finally:
        db.close()
    audit = {
        "version": VERSION,
        "inventory_senses": len(ids),
        "unique_headwords": len(heads),
        "headwords_with_candidates": len(covered),
        "missing_headwords": len(heads - covered),
        "statuses": {k: v for k, v in totals.items() if k != "reused"},
        "reused": totals["reused"],
        "sha256": digest(output),
        "bank_sha256": digest(bank),
        "index_sha256": index_sha,
        "seconds": time.monotonic() - start,
    }
    output.with_suffix(output.suffix + ".receipt.json").write_text(
        json.dumps(audit, sort_keys=True) + "\n", encoding="utf-8"
    )
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("acquire")
    a.add_argument("directory", type=Path)
    i = sub.add_parser("index")
    for name in ("hu", "ro", "output"):
        i.add_argument(name, type=Path)
    j = sub.add_parser("join")
    for name in ("index", "bank", "output"):
        j.add_argument(name, type=Path)
    j.add_argument("--links", type=Path)
    j.add_argument("--previous", type=Path)
    args = parser.parse_args()
    if args.command == "acquire":
        acquire(args.directory)
    elif args.command == "index":
        print(json.dumps(make_index(args.hu, args.ro, args.output), sort_keys=True))
    else:
        print(
            json.dumps(
                join(args.index, args.bank, args.output, args.links, args.previous), sort_keys=True
            )
        )


if __name__ == "__main__":
    main()
