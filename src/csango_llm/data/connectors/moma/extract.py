"""B02 document extraction. Retention requires a separately reviewed rights receipt."""

import argparse
import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from .collect import BASE, MAX_BYTES, NoRedirect

VILLAGES = {
    "Balusest": "m4_74",
    "Jugán": "m4_71",
    "Kelgyest": "m4_68",
    "Ploszkucény": "m4_43",
    "Szabófalva": "m4_69",
    "Tráján (Újfalu)": "m4_67",
}
CORE = {"Jugán", "Kelgyest", "Szabófalva"}
_last_request = 0.0


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def get(path: str) -> bytes:
    """Fetch a public index or linked document with bounded transient retries."""
    global _last_request
    if not re.fullmatch(r"m4_\d{2}/(?:index|m4_\d{2}_\d{2}/index(?:_simp)?)\.html", path):
        raise ValueError("Invalid source path")
    for attempt in range(3):
        time.sleep(max(0.0, 1 - (time.monotonic() - _last_request)))
        _last_request = time.monotonic()
        try:
            with urllib.request.build_opener(NoRedirect()).open(BASE + path, timeout=20) as r:
                data = r.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("Response exceeds size limit")
            return data
        except urllib.error.HTTPError as exc:
            if exc.code not in {502, 503, 504} or attempt == 2:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("Unreachable")


def discover(fetch=get) -> dict[str, list[str]]:
    result = {}
    for village, folder in VILLAGES.items():
        html = fetch(f"{folder}/index.html").decode("utf-8-sig")
        links = re.findall(r"winOpen\('([^']+/index\.html)'\)", html)
        if not links or any(not re.fullmatch(rf"{folder}_\d{{2}}/index\.html", p) for p in links):
            raise ValueError(f"Invalid index for {village}")
        result[village] = list(dict.fromkeys(f"{folder}/{p}" for p in links))
    return result


class Body(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.found = False
        self.paragraph: list[str] | None = None
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            if self.depth:
                self.depth += 1
            elif dict(attrs).get("id") == "hkszoveg":
                self.depth = 1
                self.found = True
        if self.depth and tag == "p":
            self.paragraph = []
        if self.paragraph is not None and tag == "br":
            self.paragraph.append("\n")

    def handle_endtag(self, tag):
        if tag == "p" and self.paragraph is not None:
            value = "".join(self.paragraph).strip()
            if value:
                self.paragraphs.append(value)
            self.paragraph = None
        if tag == "div" and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.paragraph is not None:
            self.paragraph.append(data)


def segment(raw: str) -> list[dict]:
    """Apply the published unmarked-first-respondent convention provisionally."""
    pattern = re.compile(r"\{(-1|[2-9]\d*)\s+([^{}]*)\}", re.S)
    segments: list[dict] = []

    def add(start: int, end: int, role: str, annotation: str | None) -> None:
        # Sentence boundaries are provisional. Offsets always refer to the raw layer.
        cursor = start
        for boundary in re.finditer(r"(?<=[.!?])\s+|\n+", raw[start:end]):
            stop = start + boundary.start()
            emit(cursor, stop, role, annotation)
            cursor = start + boundary.end()
        emit(cursor, end, role, annotation)

    def emit(start: int, end: int, role: str, annotation: str | None) -> None:
        while start < end and raw[start].isspace():
            start += 1
        while end > start and raw[end - 1].isspace():
            end -= 1
        if start < end:
            segments.append({"start": start, "end": end, "annotation": annotation, "role": role})

    pos = 0
    for match in pattern.finditer(raw):
        if match.start() > pos and raw[pos:match.start()].strip():
            gap = raw[pos:match.start()]
            role = "unknown" if "{" in gap or "}" in gap else "speaker"
            add(pos, match.start(), role, "unmarked source convention")
        add(match.start(2), match.end(2),
            "interviewer" if match.group(1) == "-1" else "speaker",
            "source role " + match.group(1))
        pos = match.end()
    if pos < len(raw) and raw[pos:].strip():
        gap = raw[pos:]
        role = "unknown" if "{" in gap or "}" in gap else "speaker"
        add(pos, len(raw), role, "unmarked source convention")
    return segments


def parse(data: bytes, village: str, path: str) -> dict:
    if village not in VILLAGES:
        raise ValueError("Unknown village")
    folder = VILLAGES[village]
    if not re.fullmatch(rf"{folder}/{folder}_\d{{2}}/index\.html", path):
        raise ValueError("Village and path mismatch")
    parser = Body()
    parser.feed(data.decode("utf-8-sig"))
    if not parser.found or not parser.paragraphs:
        raise ValueError("Missing transcript")
    raw = nfc("\n".join(parser.paragraphs))
    ident = path.split("/")[1]
    return {
        "id": "moma:" + ident, "schema_version": "1.0.0", "source_id": "moma",
        "source_locator": BASE + path, "lineage": [], "rights_ref": "moma",
        "language": None, "dialect": None, "settlement": village,
        "provenance_type": "attested", "document_group": "moma:" + ident,
        "speaker_group": None, "quality_status": "unreviewed",
        "raw": raw, "readable": None, "segments": segment(raw),
    }


def candidates(records: list[dict]) -> tuple[list[dict], dict]:
    """Clean whitespace and deduplicate review candidates, preserving duplicate links."""
    seen: dict[str, str] = {}
    output = []
    counts: Counter = Counter()
    duplicates = []
    for record in records:
        for i, part in enumerate(record["segments"]):
            ident = f"{record['id']}:s{i}"
            raw = record["raw"][part["start"]:part["end"]]
            if part["role"] != "speaker" or re.search(r"\(r\s|«|»|@", raw):
                counts["excluded_role_or_annotation"] += 1
                continue
            clean = " ".join(nfc(raw).split())
            if not clean:
                counts["empty"] += 1
                continue
            key = clean.casefold()
            if key in seen:
                duplicates.append({"id": ident, "duplicate_of": seen[key]})
                counts["duplicate"] += 1
                continue
            seen[key] = ident
            output.append({"id": ident, "document_group": record["document_group"],
                           "raw": raw, "clean": clean, "quality_status": "unreviewed",
                           "source_locator": record["source_locator"],
                           "settlement": record["settlement"],
                           "start": part["start"], "end": part["end"]})
    return output, {"rejections": dict(counts), "duplicate_links": duplicates}


def utterances(records: list[dict]) -> list[dict]:
    """Convert deduplicated core candidates to provisional A02 transcript records."""
    core = [r for r in records if r["settlement"] in CORE]
    by_id = {r["id"]: r for r in core}
    rows, _ = candidates(core)
    result = []
    for row in rows:
        parent_id, segment_id = row["id"].rsplit(":s", 1)
        parent = by_id[parent_id]
        part = parent["segments"][int(segment_id)]
        annotation = part["annotation"]
        respondent = annotation.removeprefix("source role ") if (
            annotation and annotation.startswith("source role ")
        ) else "1"
        raw = row["raw"]
        result.append({
            "id": row["id"], "schema_version": "1.0.0", "source_id": parent["source_id"],
            "source_locator": parent["source_locator"]
            + f"#nfc-codepoints={row['start']}-{row['end']}",
            "lineage": [parent_id], "rights_ref": parent["rights_ref"],
            "language": None, "dialect": None, "settlement": parent["settlement"],
            "provenance_type": "attested", "document_group": parent["document_group"],
            "speaker_group": parent["document_group"] + ":respondent-" + respondent,
            "quality_status": "unreviewed", "raw": raw, "readable": None,
            "segments": [{"start": 0, "end": len(raw), "annotation": annotation,
                          "role": "speaker"}],
        })
    return result


def derive(directory: Path) -> dict:
    """Build a separate derived receipt from a checksum-verified private export."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    data = (directory / "raw_moma.jsonl").read_bytes()
    if sha(data) != manifest["sha256"]["raw_moma.jsonl"]:
        raise ValueError("Source JSONL checksum mismatch")
    records = [json.loads(line) for line in data.decode().splitlines()]
    rows = utterances(records)
    encoded = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
    receipt = {"input_sha256": sha(data), "output_sha256": sha(encoded),
               "documents": len(records), "core_candidates": len(rows),
               "by_village": dict(Counter(r["settlement"] for r in rows)),
               "verified_utterances": 0, "validated_pairs": 0,
               "training_authorization": "unverified"}
    for name, content in (
        ("utterances_moma.jsonl", encoded),
        ("utterance-manifest.json", json.dumps(receipt, indent=2).encode()),
    ):
        target = directory / name
        if target.exists() and target.read_bytes() != content:
            raise ValueError("Existing derived artifact differs")
        if not target.exists():
            target.write_bytes(content)
    return receipt


def export(indexes: dict[str, list[str]], output: Path, limit: int, reference: str,
           resume: bool) -> dict:
    """Write a private export, checkpointing verified source bytes after each document."""
    checkpoint = output / "checkpoint.json"
    if resume:
        state = json.loads(checkpoint.read_text(encoding="utf-8"))
        if state["authorization_reference"] != reference or state["limit"] != limit:
            raise ValueError("Checkpoint authorization or limit mismatch")
    else:
        output.mkdir(parents=True, exist_ok=False)
        state = {"authorization_reference": reference, "limit": limit, "sources": {}}
    records = []
    hashes = {}
    layers = {}
    for village, paths in indexes.items():
        for path in paths:
            if len(records) >= limit:
                break
            name = path.split("/")[1] + ".html"
            target = output / name
            prior = state["sources"].get(path)
            if prior:
                data = target.read_bytes()
                if sha(data) != prior:
                    raise ValueError("Checkpoint source checksum mismatch")
            else:
                data = get(path)
            record = parse(data, village, path)
            if not prior:
                target.write_bytes(data)
                state["sources"][path] = sha(data)
                temporary = checkpoint.with_suffix(".tmp")
                temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
                temporary.replace(checkpoint)
            hashes[name] = sha(data)
            # The linked simplified transcription is a readable layer, not a
            # verified standard-Hungarian translation or normalized corpus attribute.
            if b"winOpen('index_simp.html')" in data:
                layer_path = path.removesuffix("index.html") + "index_simp.html"
                layer_name = path.split("/")[1] + "_simp.html"
                layer_prior = state["sources"].get(layer_path)
                if layer_prior:
                    layer_data = (output / layer_name).read_bytes()
                    if sha(layer_data) != layer_prior:
                        raise ValueError("Checkpoint layer checksum mismatch")
                else:
                    layer_data = get(layer_path)
                layer = Body()
                layer.feed(layer_data.decode("utf-8-sig"))
                if not layer.found or not layer.paragraphs:
                    raise ValueError("Invalid simplified transcription")
                record["readable"] = nfc("\n".join(layer.paragraphs))
                (output / layer_name).write_bytes(layer_data)
                state["sources"][layer_path] = sha(layer_data)
                hashes[layer_name] = sha(layer_data)
                layers[path] = {"readable_source": BASE + layer_path,
                                "normalized_attribute": "unverified"}
                temporary = checkpoint.with_suffix(".tmp")
                temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
                temporary.replace(checkpoint)
            records.append(record)
    cleaned, review = candidates(records)
    for name, rows in (("raw_moma.jsonl", records), ("candidates.jsonl", cleaned)):
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
        (output / name).write_bytes(data)
        hashes[name] = sha(data)
    manifest = {"index_counts": {v: len(p) for v, p in indexes.items()},
                "rights_status": "unverified", "training_authorization": "unverified",
                "documents": len(records), "candidates": len(cleaned), "review": review,
                "coverage": {
                    village: {
                        "documents": sum(r["settlement"] == village for r in records),
                        "whitespace_tokens": sum(
                            len(r["raw"].split()) for r in records if r["settlement"] == village
                        ),
                        "segments": sum(
                            len(r["segments"]) for r in records if r["settlement"] == village
                        ),
                    }
                    for village in indexes
                },
                "sha256": hashes, "layers": layers, "authorization_reference": reference}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    return manifest


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--authorization-reference")
    cli.add_argument("--internal-research", action="store_true",
                     help="Use the owner policy for private internal research only")
    cli.add_argument("--collection-authorized", action="store_true")
    cli.add_argument("--storage-authorized", action="store_true")
    cli.add_argument("--limit", type=int, default=3)
    cli.add_argument("--probe", action="store_true", help="Read public pages for aggregate counts")
    cli.add_argument("--resume", action="store_true", help="Resume a private checkpoint")
    cli.add_argument("--derive-from", type=Path, help="Convert an existing private export offline")
    args = cli.parse_args()
    if args.derive_from:
        if args.output or args.probe or args.resume:
            cli.error("--derive-from cannot be combined with output, probe or resume")
        directory = args.derive_from.resolve()
        roots = [Path(tempfile.gettempdir()).resolve(), Path("artifacts").resolve()]
        if "LOCALAPPDATA" in os.environ:
            private_root = Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data"
            roots.append(private_root.resolve())
        if not any(directory.is_relative_to(root) for root in roots):
            cli.error("Use a private export under the permitted storage roots")
        print(json.dumps(derive(directory), ensure_ascii=False, indent=2))
        return
    if not 1 <= args.limit <= 18:
        cli.error("Limit must be 1–18")
    if args.output and not (args.internal_research or (
        args.authorization_reference and args.collection_authorized and args.storage_authorized
    )):
        cli.error("Documented collection and storage authorization required")
    output = args.output.resolve() if args.output else None
    if args.internal_research and "LOCALAPPDATA" not in os.environ:
        cli.error("Internal research requires a protected local AppData directory")
    root = ((Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
            if args.internal_research else Path("artifacts").resolve())
    if args.internal_research and not root.is_dir():
        cli.error("Create and secure the private-data directory before acquisition")
    if output and (not output.is_relative_to(root) or output == root
                   or output.exists() != args.resume):
        cli.error("Use a private directory under the permitted root, or --resume")
    if args.resume and not output:
        cli.error("--resume requires --output")
    indexes = discover()
    manifest = {"index_counts": {v: len(p) for v, p in indexes.items()},
                "rights_status": "unverified", "training_authorization": "unverified",
                "documents": 0}
    if args.probe:
        if output:
            cli.error("--probe cannot be combined with retention")
        coverage = {}
        records = []
        start = time.monotonic()
        remaining = args.limit
        for village, paths in indexes.items():
            stats: Counter = Counter()
            for path in paths[:remaining]:
                record = parse(get(path), village, path)
                records.append(record)
                stats["documents"] += 1
                stats["whitespace_tokens"] += len(record["raw"].split())
                stats["segments"] += len(record["segments"])
                stats.update("role_" + s["role"] for s in record["segments"])
                remaining -= 1
            coverage[village] = dict(stats)
        cleaned, review = candidates(records)
        core_rows, core_review = candidates([r for r in records if r["settlement"] in CORE])
        manifest.update(coverage=coverage, probed_documents=len(records),
                        unreviewed_candidates=len(cleaned),
                        core_unreviewed_candidates=len(core_rows),
                        core_candidates_by_village=dict(
                            Counter(r["settlement"] for r in core_rows)
                        ),
                        core_duplicate_candidates=len(core_review["duplicate_links"]),
                        duplicate_candidates=len(review["duplicate_links"]),
                        rejected=review["rejections"],
                        probe_seconds=round(time.monotonic() - start, 3))
        # Aggregate probe results never include transcript text or record IDs.
    if output:
        reference = ("owner-internal-research-policy@4f287733aa0c687675ab8af2899e5f0270ecd9ed"
                     if args.internal_research else args.authorization_reference)
        manifest = export(indexes, output, args.limit, reference, args.resume)
    summary = {k: v for k, v in manifest.items() if k not in {"review", "sha256", "layers"}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
