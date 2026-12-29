"""Offline B04 processing. Run with ``python -m csango_llm.data.processing.normalize``."""

import argparse
import hashlib
import json
import unicodedata
from collections import Counter
from pathlib import Path

from contracts.validate import check

from .segment import segment

VERSION = "b04-1"
COMMON = ("schema_version", "source_id", "source_locator", "rights_ref", "language", "dialect",
          "settlement", "provenance_type", "document_group", "speaker_group", "quality_status")


def clean(text: str) -> str:
    """Normalize a working copy without changing punctuation or phonetic characters."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def candidates(record: dict) -> tuple[list[dict], list[dict]]:
    """Return traceable candidates and rejections; never infer a translation."""
    errors = check("raw_transcript", record)
    if errors:
        raise ValueError("invalid raw_transcript: " + "; ".join(errors))
    accepted, rejected = [], []
    for span in segment(record["raw"], record["segments"]):
        ident = f"{record['id']}:{span.start}-{span.end}"
        raw = record["raw"][span.start:span.end]
        reason = span.rejection
        if record["quality_status"] == "rejected":
            reason = "record_rejected"
        if not clean(raw) and not reason:
            reason = "empty"
        if reason:
            rejected.append({"id": ident, "record_id": record["id"], "reason": reason})
            continue
        # A document-level readable layer is not an aligned segment layer.
        whole = not record["raw"][:span.start].strip() and not record["raw"][span.end:].strip()
        readable = record["readable"] if whole else None
        flags = set(span.flags)
        if not record["language"] or not record["dialect"] or not record["document_group"]:
            flags.add("uncertain")
        accepted.append({"id": ident, "record_id": record["id"], "start": span.start,
                         "end": span.end, "cs_raw": raw, "cs_text": clean(readable or raw),
                         "flags": sorted(flags), "readable_used": readable is not None,
                         "normalization_version": VERSION,
                         **{key: record[key] for key in COMMON}, "lineage": record["lineage"]})
    return accepted, rejected


def _index(rows: list[dict], schema: str | None = None) -> dict[str, dict]:
    result = {}
    for row in rows:
        if schema and (errors := check(schema, row)):
            raise ValueError(f"invalid {schema}: {errors}")
        ident = row["id"]
        if ident in result:
            raise ValueError(f"duplicate ID: {ident}")
        result[ident] = row
    return result


def process(records: list[dict], assignments: list[dict], alignments: list[dict],
            registry: list[dict], *, fixture: bool = False) -> dict:
    """Process assigned records; alignments explicitly supply Hungarian text by span ID.

    Group checks precede output. Release mode requires documented storage and
    data and derivative distribution permission; it does not authorize training or evaluation.
    """
    by_id = _index(records, "raw_transcript")
    splits = _index(assignments, "split_assignment")
    aligned = _index(alignments)
    rights = _index(registry, "source_registry")
    if set(splits) != set(by_id):
        raise ValueError("assignments must cover exactly the input record IDs")
    if fixture and any(not r["source_id"].startswith("fixture:") for r in records):
        raise ValueError("fixture mode requires fixture: source IDs")
    links: dict[tuple[str, str], tuple[str, str, str]] = {}
    versions = set()
    prepared = {ident: candidates(record) for ident, record in by_id.items()}
    for ident, record in by_id.items():
        assignment = splits[ident]
        fields = tuple(field for field in COMMON if field != "schema_version")
        for field in fields:
            if assignment[field] != record[field]:
                raise ValueError(f"assignment metadata mismatch: {ident} {field}")
        versions.add(assignment["dataset_version"])
        if not fixture:
            receipt = rights.get(record["rights_ref"])
            if not receipt or receipt["source_locator"] != record["source_id"]:
                raise ValueError(f"missing or mismatched rights receipt: {ident}")
            for action in ("store", "distribute_data", "distribute_derivatives"):
                if receipt["rights"][action]["value"] != "allowed":
                    raise ValueError(f"rights not allowed: {ident} {action}")
        keys = [("text", clean(record["raw"]).casefold())]
        keys += [("text", clean(span["cs_raw"]).casefold()) for span in prepared[ident][0]]
        keys += [(field, record[field]) for field in ("document_group", "speaker_group")
                 if record[field]]
        group = (assignment["group_id"], assignment["split"], assignment["dataset_version"])
        keys.append(("group_id", group[0]))
        for key in keys:
            if key in links and links[key] != group:
                raise ValueError(f"inconsistent connected group: {ident}")
            links[key] = group
    if len(versions) > 1:
        raise ValueError("mixed dataset versions")
    rows, pairs, ledger = [], [], []
    seen_spans = set()
    for ident in sorted(by_id):
        record = by_id[ident]
        spans, rejected = prepared[ident]
        for rejection in rejected:
            rejection["split"] = splits[ident]["split"]
        ledger.extend(rejected)
        for span in spans:
            span["split"] = splits[ident]["split"]
            span["group_id"] = splits[ident]["group_id"]
            seen_spans.add(span["id"])
            rows.append(span)
            alignment = aligned.get(span["id"])
            if alignment is None:
                continue
            fields = set(alignment)
            if fields - {"id", "hu", "hu_hint", "source_origin", "confidence"}:
                raise ValueError("unknown alignment field")
            if "hu_hint" in alignment:
                hint = clean(alignment["hu_hint"])
                if not hint:
                    raise ValueError("empty Hungarian hint")
                span["hu_hint"] = hint
            if "hu" not in alignment:
                if fields != {"id", "hu_hint"}:
                    raise ValueError("hint-only alignment requires id and hu_hint")
                continue
            if not {"id", "hu", "source_origin", "confidence"} <= fields:
                raise ValueError("alignment requires id, hu, source_origin, confidence")
            if record["provenance_type"] == "synthetic":
                raise ValueError("synthetic pairs require the synthetic_pair contract")
            hu = clean(alignment["hu"])
            if not hu:
                raise ValueError("empty Hungarian alignment")
            pair = {field: record[field] for field in COMMON}
            pair.update(id=span["id"], lineage=[*record["lineage"], ident], hu=hu,
                        cs_raw=span["cs_raw"], cs_text=span["cs_text"],
                        target_origin=record["provenance_type"],
                        source_origin=alignment["source_origin"],
                        confidence=alignment["confidence"],
                        split=splits[ident]["split"], normalization_version=VERSION)
            if "uncertain" in span["flags"]:
                pair.update(quality_status="uncertain", confidence="low")
            if errors := check("sentence_pair", pair):
                raise ValueError(f"invalid sentence_pair: {errors}")
            pairs.append(pair)
    if set(aligned) - seen_spans:
        raise ValueError("alignment references missing or rejected span")
    return {"candidates": rows, "sentence_pairs": pairs, "rejections": ledger,
            "counts": {"records": len(records), "candidates": len(rows), "pairs": len(pairs),
                       "rejected": len(ledger),
                       "reasons": dict(sorted(Counter(r["reason"] for r in ledger).items()))}}


def _read(path: Path | None) -> list[dict]:
    if path is None:
        return []
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("expected object")
                rows.append(row)
            except ValueError as exc:
                raise ValueError(f"{path.name}:{number}: invalid JSON object") from exc
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--assignments", required=True, type=Path)
    parser.add_argument("--alignments", type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new private output directory")
    parser.add_argument("--fixture", action="store_true", help="artificial fixture only")
    args = parser.parse_args()
    if not args.fixture and not args.registry:
        parser.error("--registry is required outside fixture mode")
    if not args.fixture and not args.output.resolve().is_relative_to(Path("artifacts").resolve()):
        parser.error("release output must be under the private artifacts directory")
    try:
        result = process(_read(args.raw), _read(args.assignments), _read(args.alignments),
                         _read(args.registry), fixture=args.fixture)
        args.output.mkdir(parents=True, exist_ok=False)
        hashes = {}
        for split in ("train", "validation", "test"):
            directory = args.output / split
            directory.mkdir()
            for name in ("candidates", "sentence_pairs", "rejections"):
                data = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                               for row in result[name] if row["split"] == split).encode("utf-8")
                filename = f"{split}/{name}.jsonl"
                (args.output / filename).write_bytes(data)
                hashes[filename] = hashlib.sha256(data).hexdigest()
        receipt = {"mode": "fixture" if args.fixture else "release", "version": VERSION,
                   "counts": result["counts"], "sha256": hashes}
        (args.output / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n",
                                                   encoding="utf-8")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"processing failed: {exc}\n")


if __name__ == "__main__":
    main()
