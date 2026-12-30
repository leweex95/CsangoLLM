"""Offline B04 processing. Run with ``python -m csango_llm.data.processing.normalize``."""

import argparse
import hashlib
import json
import os
import re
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


def model_text(text: str, *, editorial_brackets: bool = False) -> str:
    """Prepare model-facing text without changing the stored evidence.

    Remove standalone bracketed editorial additions only for sources whose
    transcription convention has been verified. Unknown, nested, unbalanced,
    escaped and word-internal brackets require review instead of guessing.
    """
    text = clean(text)
    if not text:
        raise ValueError("empty_model_text")
    if "[" not in text and "]" not in text:
        return text
    if not editorial_brackets:
        raise ValueError("unverified_brackets")
    if re.search(r"\\[\[\]]|[\w\u0300-\u036f]\[|\][\w\u0300-\u036f]", text):
        raise ValueError("ambiguous_brackets")
    pattern = re.compile(r"\[[^\[\]]*\]")
    remainder = pattern.sub("", text)
    if "[" in remainder or "]" in remainder:
        raise ValueError("ambiguous_brackets")
    # Avoid leaving a space before punctuation when an insertion is removed.
    text = re.sub(r"\s*\[[^\[\]]*\](?=[,.;:!?])", "", text)
    result = clean(pattern.sub(" ", text))
    if not result:
        raise ValueError("empty_model_text")
    return result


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
            registry: list[dict], *, fixture: bool = False,
            research_authorization: str | None = None) -> dict:
    """Process assigned records; alignments explicitly supply Hungarian text by span ID.

    Group checks precede output. Release mode requires documented storage and
    data and derivative distribution permission; it does not authorize training or evaluation.
    """
    by_id = _index(records, "raw_transcript")
    splits = _index(assignments, "split_assignment")
    aligned = _index(alignments)
    rights = _index(registry, "source_registry")
    if research_authorization and (alignments or any(r["source_id"] != "moma" for r in records)):
        raise ValueError("internal research mode accepts MoMa transcripts without translations")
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
        if not fixture and not research_authorization:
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


def verify_frozen(records: list[dict], assignments: list[dict], manifest: Path) -> None:
    """Verify B07's canonical record hashes and exact assignment/audit bytes."""
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    def digest(value: object) -> str:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    if data["input_kind"] != "raw_transcript":
        raise ValueError("expected a source partition")
    hashes = {r["id"]: digest(r) for r in records}
    if len(hashes) != len(records) or hashes != data["record_hashes"]:
        raise ValueError("B07 record hashes differ")
    if digest(hashes) != data["input_sha256"]:
        raise ValueError("B07 input hash differs")
    for name, key in (("split_assignment.jsonl", "assignment_sha256"),
                      ("group_duplicate_audit.json", "audit_sha256")):
        if hashlib.sha256((manifest.parent / name).read_bytes()).hexdigest() != data[key]:
            raise ValueError(f"B07 {name} checksum differs")
    if assignments != _read(manifest.parent / "split_assignment.jsonl"):
        raise ValueError("assignments differ from frozen B07 file")
    if {r["id"] for r in assignments} != set(hashes):
        raise ValueError("B07 assignment IDs differ")


def research_metrics(records: list[dict], assignments: list[dict], result: dict) -> dict:
    """Aggregate record outcomes and span reasons without exposing private IDs."""
    splits = {a["id"]: a["split"] for a in assignments}
    accepted = {c["record_id"] for c in result["candidates"]}
    buckets: dict[str, dict] = {}
    for record in records:
        split = splits[record["id"]]
        village = record["settlement"] or "unknown"
        bucket = buckets.setdefault(split, {}).setdefault(
            village, {"accepted_records": 0, "rejected_records": 0, "reasons": {}}
        )
        key = "accepted_records" if record["id"] in accepted else "rejected_records"
        bucket[key] += 1
    by_id = {r["id"]: r for r in records}
    for rejection in result["rejections"]:
        ident = rejection["record_id"]
        bucket = buckets[splits[ident]][by_id[ident]["settlement"] or "unknown"]["reasons"]
        reason = rejection["reason"]
        bucket[reason] = bucket.get(reason, 0) + 1
    return {"by_split_village": buckets, "provenance_records_checked": len(records),
            "candidate_offsets_checked": len(result["candidates"])}


def verify_parents(records: list[dict], parents: list[dict]) -> dict:
    """Check B02 source slices and metadata without exposing transcript content."""
    by_id = _index(parents, "raw_transcript")
    for record in records:
        parent = by_id.get(record["lineage"][0]) if record["lineage"] else None
        match = re.search(r"#nfc-codepoints=(\d+)-(\d+)$", record["source_locator"])
        if not parent or not match:
            raise ValueError("missing parent or source offset")
        start, end = int(match[1]), int(match[2])
        if not 0 <= start <= end <= len(parent["raw"]) or parent["raw"][start:end] != record["raw"]:
            raise ValueError("parent slice mismatch")
        if any(record[k] != parent[k] for k in
               ("source_id", "rights_ref", "document_group", "settlement")):
            raise ValueError("parent metadata mismatch")
    return {"parent_records_matched": len(records), "exact_parent_slices": len(records),
            "parent_metadata_matches": len(records)}


def quarantine(records: list[dict], assignments: list[dict], manifest: Path,
               expected_hash: str, assignment_hash: str) -> tuple[list[dict], list[dict], dict]:
    """Apply B07's ID quarantine and remove descendants before candidate extraction."""
    content = manifest.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected_hash:
        raise ValueError("quarantine checksum differs")
    data = json.loads(content)
    if data["assignment_sha256"] != assignment_hash:
        raise ValueError("quarantine assignment checksum differs")
    excluded = set(data["excluded_ids"])
    ids = {r["id"] for r in records}
    if not excluded <= ids:
        raise ValueError("quarantine references unknown records")
    initial = len(excluded)
    while True:
        descendants = {r["id"] for r in records if any(
            parent in excluded or any(parent.startswith(i + ":") for i in excluded)
            for parent in r["lineage"]
        ) or any(r["id"].startswith(i + ":") for i in excluded)}
        if descendants <= excluded:
            break
        excluded |= descendants
    return ([r for r in records if r["id"] not in excluded],
            [a for a in assignments if a["id"] not in excluded],
            {"quarantined_records": initial, "additional_descendants": len(excluded) - initial})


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
    parser.add_argument("--research-authorization", help="documented local MoMa research reference")
    parser.add_argument("--frozen-manifest", type=Path, help="B07 source partition manifest")
    parser.add_argument("--parent-records", type=Path, help="B02 source documents for provenance")
    parser.add_argument("--quarantine", type=Path, help="B07 private quarantine manifest")
    parser.add_argument("--quarantine-sha256", help="expected B07 quarantine checksum")
    args = parser.parse_args()
    if args.research_authorization and (args.fixture or args.alignments or not args.frozen_manifest
                                        or not args.parent_records or not args.quarantine
                                        or not args.quarantine_sha256):
        parser.error("research mode requires frozen, parent and quarantine inputs")
    if args.research_authorization:
        private_root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
        if not args.output.resolve().is_relative_to(private_root):
            parser.error("research output must be under the private research directory")
    elif not args.fixture and not args.registry:
        parser.error("--registry is required outside fixture mode")
    if (not args.fixture and not args.research_authorization
            and not args.output.resolve().is_relative_to(Path("artifacts").resolve())):
        parser.error("release output must be under the private artifacts directory")
    try:
        records, assignments = _read(args.raw), _read(args.assignments)
        if args.frozen_manifest:
            verify_frozen(records, assignments, args.frozen_manifest)
        quarantine_counts = {}
        if args.quarantine:
            if not args.frozen_manifest or not args.quarantine_sha256:
                raise ValueError("quarantine requires frozen manifest and checksum")
            frozen = json.loads(args.frozen_manifest.read_text(encoding="utf-8-sig"))
            records, assignments, quarantine_counts = quarantine(
                records, assignments, args.quarantine, args.quarantine_sha256,
                frozen["assignment_sha256"]
            )
        provenance = {}
        if args.parent_records:
            provenance = verify_parents(records, _read(args.parent_records))
        result = process(records, assignments, _read(args.alignments), _read(args.registry),
                         fixture=args.fixture, research_authorization=args.research_authorization)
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
        mode = "release"
        if args.fixture:
            mode = "fixture"
        elif args.research_authorization:
            mode = "research"
        receipt = {"mode": mode, "version": VERSION,
                   "counts": result["counts"], "sha256": hashes}
        if args.research_authorization:
            receipt["authorization_reference"] = args.research_authorization
            receipt["metrics"] = research_metrics(records, assignments, result)
            receipt["metrics"].update(provenance)
            receipt["metrics"].update(quarantine_counts)
        (args.output / "manifest.json").write_bytes((json.dumps(receipt, indent=2) + "\n").encode())
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"processing failed: {exc}\n")


if __name__ == "__main__":
    main()
