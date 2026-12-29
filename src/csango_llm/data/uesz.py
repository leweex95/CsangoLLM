"""Local-only ÚESz PDF extraction. PDF text and checkpoints are restricted artifacts."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from csango_llm.data.uesz_audit import FIELDS

VERSION = 4
LANGUAGES = {
    "szláv": "Slavic", "szlovák": "Slovak", "szerbhorvát": "Serbo-Croatian",
    "román": "Romanian", "német": "German", "latin": "Latin", "török": "Turkic",
    "olasz": "Italian", "francia": "French", "angol": "English",
    "orosz": "Russian", "jiddis": "Yiddish", "görög": "Greek",
}


def write_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def is_entry_heading(spans: list[dict[str, str]], index: int) -> bool:
    if spans[index]["font"] != "Georgia-BoldItalic":
        return False
    prefix = []
    following = ""
    for candidate in spans[index + 1:index + 12]:
        part = candidate["text"].strip()
        if not part or (candidate["font"] == "Georgia-Bold" and len(part) <= 3):
            continue
        if re.fullmatch(r"(?:[†∆]|[‹〈<][^›〉>]{1,12}[›〉>]|"
                        r"\[[^\]]{1,12}\])", part):
            prefix.append(part)
            continue
        following = " ".join([*prefix, part])
        break
    return bool(re.match(r"^(?:[†∆‹〈<\[\w/0-9›〉>\] ]{0,30}A:|[×→])", following))


def index_pdf(pdf: Path, work: Path) -> tuple[list[dict[str, Any]], str]:
    """Checkpoint pages atomically. Entries are assembled across page boundaries."""
    pymupdf = importlib.import_module("pymupdf")
    digest = sha256(pdf)
    work = work / f"v{VERSION}-{digest}"
    work.mkdir(parents=True, exist_ok=True)
    pages: list[list[dict[str, str]]] = []
    with pymupdf.open(pdf) as document:
        for number, page in enumerate(document):
            checkpoint = work / f"page-{number + 1:05d}.json"
            if checkpoint.exists():
                spans = json.loads(checkpoint.read_text(encoding="utf-8"))
            else:
                spans = []
                for block in page.get_text("dict", sort=True)["blocks"]:
                    for line in block.get("lines", []):
                        for span in line["spans"]:
                            if 35 <= span["bbox"][1] <= page.rect.height - 35:
                                spans.append({"font": span["font"], "text": span["text"]})
                write_json(checkpoint, spans)
            pages.append(spans)
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for page_number, spans in enumerate(pages, 1):
        for index, span in enumerate(spans):
            value = span["text"].strip()
            if not value:
                continue
            if is_entry_heading(spans, index):
                current = {
                    "heading": value, "start_page": page_number, "end_page": page_number,
                    "parts": [], "ordinal": len(entries),
                }
                entries.append(current)
            elif current is not None:
                if (span["font"] == "Georgia-Bold" and
                        re.fullmatch(r"[\d¹²³⁴⁵⁶⁷⁸⁹]+", value)):
                    current["heading"] += value
                else:
                    current["parts"].append(value)
                current["end_page"] = page_number
    return entries, digest


def parse_entry(entry: dict[str, Any], digest: str, source: str) -> dict[str, Any]:
    """Keep verbatim evidence separate from tentative normalized classifications."""
    text = " ".join(entry["parts"])
    markers = list(re.finditer(r"(?<!\w)(A|J|Sz):|([■⌂])", text))
    sections: dict[str, list[str]] = defaultdict(list)
    for i, marker in enumerate(markers):
        end = markers[i + 1].start() if i + 1 < len(markers) else len(text)
        sections[marker.group(1) or marker.group(2)].append(text[marker.end():end].strip())
    historical = " ".join(sections.get("A", []))
    senses = " ".join(sections.get("J", []))
    origin = " ".join(sections.get("■", []))
    attestations = []
    ambiguous_dates = False
    for part in historical.split(";"):
        # A date belongs to an attestation only at the start of its item.
        # Parenthetical dates can describe a manuscript or source instead.
        match = re.match(r"\s*(?:[\[?†]\s*)?(\d{3,4})(?!\d)"
                         r"(\s*(?:[eku]\.|[/]|[–-]\d{2,4}/?|\?)*)", part)
        if match and 1000 <= int(match.group(1)) <= 2099:
            ambiguous = bool(re.search(r"\?|†\s*\d|\[\s*\d", part))
            ambiguous_dates |= ambiguous
            remainder = part[match.end():].strip()
            citation = re.search(r"\(([^()]*)\)\s*[#↑?]*\s*$", remainder)
            attestations.append({
                "year": int(match.group(1)), "qualifier_raw": match.group(2).strip(),
                "ambiguous": ambiguous,
                "form_raw": remainder[:citation.start()].strip() if citation else None,
                "source_ref_raw": citation.group(1) if citation else None,
                "evidence_raw": part.strip(),
            })
    years = [item["year"] for item in attestations]
    donor = re.search(r"^\s*(\w+)(?:\s*\([^)]{1,40}\))?\s+jövevényszó",
                      origin, re.IGNORECASE)
    donor_label = donor.group(1).lower() if donor else None
    origin_class = next(
        (label for phrase, label in (
            ("jövevényszó", "borrowing"), ("örökség", "inherited"),
            ("származékszó", "derivation"), ("összetett szó", "compound"),
            ("onomatopoetikus", "onomatopoeia"),
        ) if phrase in origin.lower().split("|", 1)[0]),
        None,
    )
    heading = entry["heading"]
    homonym = re.search(r"([\d¹²³⁴⁵⁶⁷⁸⁹]+)$", heading)
    crossref = not historical and bool(re.search(r"[→×]", text))
    semantic = [
        sentence.strip() for sentence in re.split(r"(?<=\.)\s+", origin)
        if re.search(r"jelentésváltoz|jelentésfejlőd|metoními|metafor|"
                     r"jelentést (?:kap|nyer)|jelentése.*(?:lett|vált)", sentence, re.IGNORECASE)
    ]
    sense_markers = []
    for marker in re.finditer(r"(?<!\w)([1-9])\.\s+(?=\d{3,4}|[’‘‹〈])", senses):
        if int(marker.group(1)) == len(sense_markers) + 1:
            sense_markers.append(marker)
    parsed_senses = []
    if sense_markers:
        for i, marker in enumerate(sense_markers):
            end = sense_markers[i + 1].start() if i + 1 < len(sense_markers) else len(senses)
            parsed_senses.append({"number": int(marker.group(1)),
                                  "evidence_raw": senses[marker.end():end].strip()})
    elif senses:
        parsed_senses.append({"number": None, "evidence_raw": senses})
    return {
        "id": f"{digest}:{entry['ordinal']}",
        "headword_raw": heading, "homonym_raw": homonym.group(1) if homonym else None,
        "source_url": source, "source_sha256": digest,
        "page_start": entry["start_page"], "page_end": entry["end_page"],
        "attestations": attestations,
        "earliest_reported_year": min(years) if years and not ambiguous_dates else None,
        "senses": parsed_senses,
        "origin_evidence_raw": origin or None, "sense_evidence_raw": senses or None,
        "semantic_development_evidence": semantic,
        "cross_references_raw": re.findall(r"→\s*([\w¹²³⁴⁵⁶⁷⁸⁹-]+)", text),
        "cross_reference": crossref,
        "inferred": {
            "origin_class": origin_class,
            "donor_language": LANGUAGES.get(donor_label) if donor_label else None,
            "donor_label_raw": donor_label,
        },
        "status": "quarantined" if ambiguous_dates else "extracted_unreviewed",
        "quarantine_reasons": ["ambiguous_date_annotation"] if ambiguous_dates else [],
    }


def stratified(entries: list[dict[str, Any]], count: int, seed: int) -> list[dict[str, Any]]:
    if count > len(entries):
        raise ValueError(f"Requested {count} entries from {len(entries)} candidates")
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    last_page = max(e["start_page"] for e in entries)
    for entry in entries:
        groups[min(9, (entry["start_page"] - 1) * 10 // last_page)].append(entry)
    rng = random.Random(seed)
    for group in groups.values():
        rng.shuffle(group)
    selected = []
    while len(selected) < count:
        for key in sorted(groups):
            if groups[key] and len(selected) < count:
                selected.append(groups[key].pop())
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--source", required=True, help="Official PDF URL")
    parser.add_argument("--work", type=Path, default=Path("artifacts/uesz"))
    parser.add_argument("--sample", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--full", action="store_true", help="Requires a validated accuracy gate")
    parser.add_argument("--gate", type=Path, help="Local validation report for this PDF")
    args = parser.parse_args()
    start = time.perf_counter()
    entries, digest = index_pdf(args.pdf, args.work)
    if args.full:
        if args.gate is None:
            parser.error("--full requires --gate")
        gate = json.loads(args.gate.read_text(encoding="utf-8"))
        scores = gate.get("metrics", {})
        if (gate.get("source_sha256") != digest or gate.get("validated_entries") != 50
                or not set(FIELDS).issubset(scores)
                or any(not isinstance(scores[f].get(k), (int, float))
                       or not 0.95 <= scores[f][k] <= 1
                       for f in FIELDS for k in ("precision", "recall"))
                or gate.get("pipeline_sha256") != sha256(Path(__file__))
                or gate.get("pipeline_version") != VERSION
                or not gate.get("manual_visual_review")):
            parser.error("Validation gate not satisfied")
        selected = entries
    else:
        if args.sample < 1:
            parser.error("--sample must be positive")
        selected = stratified(entries, args.sample, args.seed)
    args.work.mkdir(parents=True, exist_ok=True)
    mode = "full" if args.full else f"sample-{args.sample}-{args.seed}"
    output = args.work / f"{digest}-{mode}.jsonl"
    temporary = output.with_suffix(".tmp")
    rejected = [e for e in selected if not e["heading"].strip() or len(e["heading"]) > 120]
    write_json(args.work / f"{digest}-{mode}-rejected.json", [
        {"ordinal": e["ordinal"], "page": e["start_page"], "reason": "invalid_heading"}
        for e in rejected
    ])
    records = [
        parse_entry(e, digest, args.source) for e in selected
        if e["heading"].strip() and len(e["heading"]) <= 120
    ]
    quarantined = [r for r in records if r["status"] == "quarantined"]
    accepted = [r for r in records if r["status"] != "quarantined"]
    with temporary.open("w", encoding="utf-8") as stream:
        for record in accepted:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    temporary.replace(output)
    quarantine_path = output.with_suffix(".quarantine.jsonl")
    temporary = quarantine_path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        for record in quarantined:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    temporary.replace(quarantine_path)
    report = {
        "pipeline_version": VERSION, "source_sha256": digest, "source": args.source,
        "indexed_candidates": len(entries), "output_records": len(accepted),
        "quarantined_entries": len(quarantined),
        "rejected_entries": len(rejected), "seed": args.seed, "mode": mode,
        "pipeline_sha256": sha256(Path(__file__)),
        "field_completeness": {
            field: sum(bool(r[field]) for r in records)
            for field in ("headword_raw", "attestations", "origin_evidence_raw",
                          "sense_evidence_raw", "earliest_reported_year")
        },
        "runtime_seconds": round(time.perf_counter() - start, 3),
    }
    write_json(output.with_suffix(".summary.json"), report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()

