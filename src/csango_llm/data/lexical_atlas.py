"""Private atlas from explicitly authorized, train-only annotated observations."""
import argparse
import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

VILLAGES = ("Szabófalva", "Kelgyest", "Ploszkucény", "Jugán", "Balusest", "Tráján")


def norm(s):
    return unicodedata.normalize("NFC", s).casefold().strip()


def tokens(text):
    start = None
    for i, char in enumerate(text + " "):
        category = unicodedata.category(char)
        if category.startswith("L") or (start is not None and category.startswith("M")):
            if start is None:
                start = i
        elif start is not None:
            yield text[start:i], start, i
            start = None


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j-1] + (x != y)))
        row = nxt
    return row[-1]


def unaccent(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def suggestions(entries):
    """Find nearby spellings for review without changing group membership."""
    index = defaultdict(set)
    keys = {}
    for e in entries:
        form = norm(e["canonical"])
        variants = {form, unaccent(form)}
        variants |= {s[:i] + s[i+1:] for s in list(variants) for i in range(len(s))}
        keys[e["id"]] = variants
        if len(form) >= 3:
            for key in variants:
                index[key].add(e["id"])
    by_id = {e["id"]: e for e in entries}
    for e in entries:
        form = norm(e["canonical"])
        candidates = set().union(*(index[k] for k in keys[e["id"]])) if len(form) >= 3 else set()
        scored = []
        for ident in candidates - {e["id"]}:
            other = norm(by_id[ident]["canonical"])
            d = distance(unaccent(form), unaccent(other))
            if d <= 1:
                score = 1 - (d + (0.25 if form != other and unaccent(form) == unaccent(other)
                                    else 0)) / max(len(form), len(other))
                scored.append((score, ident))
        e["candidates"] = [{"id": ident, "form": by_id[ident]["canonical"],
                            "orthographic_score": round(score, 3)}
                           for score, ident in sorted(scored, key=lambda x: (-x[0], x[1]))[:3]]


def build(rows, *, allow_research=False) -> dict[str, Any]:
    """Only explicit sense IDs group observations; spelling suggests review candidates."""
    groups = defaultdict(list)
    seen = set()
    totals = Counter()
    for r in rows:
        allowed = ("train", "research") if allow_research else ("train",)
        if r.get("split") not in allowed or r.get("quarantined") is not False:
            raise ValueError("Only explicitly non-quarantined training records allowed")
        if r["village"] not in VILLAGES:
            raise ValueError("Unknown village")
        for key in ("id", "form", "source", "document", "sense_id", "context"):
            if not isinstance(r.get(key), str) or not r[key]:
                raise ValueError("Missing " + key)
        if r["id"] in seen:
            raise ValueError("Duplicate observation ID")
        seen.add(r["id"])
        totals[r["village"]] += 1
        groups[r["sense_id"]].append(r)
    entries = []
    for ident, items in sorted(groups.items()):
        items.sort(key=lambda r: r["id"])
        forms = defaultdict(list)
        for r in items:
            forms[r["form"]].append(r)
        variants = []
        for form, occurrences in sorted(forms.items()):
            counts = Counter(r["village"] for r in occurrences)
            # Equal weight to each observed village; one vote per document per village.
            docs = {(r["village"], r["source"], r["document"]) for r in occurrences}
            all_docs = {(r["village"], r["source"], r["document"]) for r in items}
            adjusted = sum(
                sum(d[0] == v for d in docs) / sum(d[0] == v for d in all_docs)
                for v in sorted({d[0] for d in all_docs})
            ) / len({d[0] for d in all_docs})
            variants.append(dict(form=form, count=len(occurrences), villages=dict(counts),
                                 raw=len(occurrences)/len(items), adjusted=adjusted,
                                 documents=len(docs)))
        best = min(variants, key=lambda v: (-v["adjusted"], -v["documents"], v["form"]))
        meta = sorted(items, key=lambda r: r["id"])[0]
        entries.append(dict(id=ident, hu=meta.get("hu", ""), ro=meta.get("ro", ""),
                            pos=meta.get("pos", "unknown"), sense=meta.get("sense", ident),
                            status=meta.get("status", "unreviewed surface group"),
                            canonical=best["form"],
                            provisional=best["documents"] < 3, variants=variants,
                            observations=items, count=len(items)))
    suggestions(entries)
    chars = Counter(c for e in entries for r in e["observations"] for c in r["form"])
    return dict(version=1, villages=VILLAGES, totals=dict(totals), entries=entries,
                character_inventory=dict(sorted(chars.items())))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("--sha256", required=True)
    p.add_argument("--authorization", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    raw = a.input.read_bytes()
    if not a.authorization.strip() or hashlib.sha256(raw).hexdigest() != a.sha256:
        p.error("Authorization reference and matching input hash required")
    if "artifacts" not in a.output.resolve().parts:
        p.error("Output must be under artifacts")
    data = build(json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip())
    data["input_sha256"] = a.sha256
    data["authorization"] = a.authorization
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
