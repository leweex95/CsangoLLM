"""Aggregate explicitly reviewed lexical alignments without inferring translations."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from contracts.validate import check

RELATIONS = {"semantic", "inflection", "phrase", "spelling"}
NORTHERN = {"Northern Csángó", "Northern Csango"}


def _contains(text: str, form: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(form) + r"(?!\w)", text))


def _hash(value: object) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def extract(
    items: Sequence[Mapping[str, Any]],
    assignments: Mapping[str, Mapping[str, Any]],
    registries: Mapping[str, Mapping[str, Any]],
    dictionary_clearances: Mapping[str, str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return A02 entries and a sidecar audit. Inputs require human-reviewed alignments.

    Each item contains record, kind, assignment_id and alignment. Dictionary
    clearances map source IDs to split-steward overlap review references.
    """
    clearances = dictionary_clearances or {}
    versions: set[str] = set()
    splits: dict[str, set[str]] = {}
    for aid, assignment in assignments.items():
        if check("split_assignment", assignment) or aid != assignment["id"]:
            raise ValueError("invalid assignment index")
        versions.add(assignment["dataset_version"])
        splits.setdefault(assignment["group_id"], set()).add(assignment["split"])
    if len(versions) > 1 or any(len(values) > 1 for values in splits.values()):
        raise ValueError("inconsistent frozen partition")
    groups: dict[str, dict[str, Any]] = {}
    reasons: Counter[str] = Counter()
    seen: set[str] = set()
    for item in items:
        record = item.get("record", {})
        alignment = item.get("alignment", {})
        kind = item.get("kind")
        if kind == "corpus":
            aid = item.get("assignment_id", "")
            assignment = assignments.get(aid)
            if not assignment or check("split_assignment", assignment):
                reasons["invalid_assignment"] += 1
                continue
            if assignment["split"] != "train":
                reasons["held_out"] += 1
                continue
            if aid != record.get("id") and aid not in record.get("lineage", []):
                reasons["assignment_lineage"] += 1
                continue
            if assignment["source_id"] != record.get("source_id"):
                reasons["assignment_source"] += 1
                continue
            schema = "sentence_pair"
        elif kind == "dictionary":
            if not clearances.get(record.get("source_id", "")):
                reasons["dictionary_overlap_unreviewed"] += 1
                continue
            schema = "raw_lexicon"
        else:
            reasons["unknown_kind"] += 1
            continue
        if check(schema, record):
            reasons["invalid_record"] += 1
            continue
        if (
            record["provenance_type"] != "attested"
            or record["quality_status"] != "accepted"
            or record["dialect"] not in NORTHERN
        ):
            reasons["unverified_attestation"] += 1
            continue
        if kind == "corpus" and (
            record["split"] != "train" or record["target_origin"] != "attested"
            or record["source_origin"] != "attested"
        ):
            reasons["not_train_attested"] += 1
            continue
        registry = registries.get(record["rights_ref"])
        if (
            not registry or check("source_registry", registry)
            or registry["source_locator"] != record["source_id"]
            or any(
                registry["rights"][action]["value"] != "allowed" for action in ("store", "train")
            )
        ):
            reasons["rights_unverified"] += 1
            continue
        fields = ("hu", "cs", "lemma", "gloss", "relation", "review_ref", "confidence")
        if (
            alignment.get("status") != "accepted"
            or any(not isinstance(alignment.get(k), str) or not alignment[k].strip()
                   for k in fields)
            or alignment["relation"] not in RELATIONS
            or alignment["confidence"] not in {"low", "medium", "high"}
            or any(unicodedata.normalize("NFC", alignment[k]) != alignment[k] for k in fields)
        ):
            reasons["unreviewed_alignment"] += 1
            continue
        hu_text = record["hu"] if kind == "corpus" else record["gloss"] or ""
        cs_text = record["cs_text"] if kind == "corpus" else record["raw_form"]
        if not _contains(hu_text, alignment["hu"]) or not _contains(cs_text, alignment["cs"]):
            reasons["unaligned_form"] += 1
            continue
        evidence = record["id"]
        fingerprint = _hash([
            record["source_id"], evidence, alignment["hu"], alignment["cs"],
            alignment["lemma"], alignment["gloss"], alignment["relation"],
            alignment.get("morphology"), alignment.get("phonetic"),
        ])
        if fingerprint in seen:
            reasons["duplicate_evidence"] += 1
            continue
        seen.add(fingerprint)
        key = _hash([
            record["source_id"], record["source_locator"], record["rights_ref"],
            record["language"], record["dialect"], record["settlement"],
            alignment["lemma"], alignment["gloss"], alignment["relation"],
            alignment.get("morphology"), alignment.get("phonetic"),
        ])
        if key not in groups:
            groups[key] = {"record": dict(record), "alignment": dict(alignment),
                           "forms": set(), "evidence": set(), "lineage": set(),
                           "documents": set(), "speakers": set(), "reviews": set(),
                           "confidence": set(), "occurrences": 0}
        group = groups[key]
        group["forms"].add((alignment["hu"], alignment["cs"]))
        group["evidence"].add(evidence)
        group["lineage"].update(record["lineage"])
        group["lineage"].add(evidence)
        group["documents"].add(record["document_group"])
        group["speakers"].add(record["speaker_group"])
        group["reviews"].add(alignment["review_ref"])
        group["confidence"].add(alignment["confidence"])
        group["occurrences"] += 1

    entries = []
    audit = {}
    for key, group in sorted(groups.items()):
        record, alignment = group["record"], group["alignment"]
        ident = "lex-" + key
        entry = {
            "id": ident, "schema_version": "1.0.0",
            "source_id": record["source_id"], "source_locator": record["source_locator"],
            "lineage": sorted(group["lineage"]), "rights_ref": record["rights_ref"],
            "language": record["language"], "dialect": record["dialect"],
            "settlement": record["settlement"], "provenance_type": "attested",
            "document_group": next(iter(group["documents"])) if len(group["documents"]) == 1
            else None,
            "speaker_group": next(iter(group["speakers"])) if len(group["speakers"]) == 1
            else None,
            "quality_status": "accepted",
            "forms": [{"hu": hu, "cs": cs} for hu, cs in sorted(group["forms"])],
            "lemma": alignment["lemma"], "gloss": alignment["gloss"],
            "evidence_ids": sorted(group["evidence"]),
        }
        errors = check("attested_lexicon", entry)
        if errors:
            raise ValueError(f"invalid output: {errors}")
        entries.append(entry)
        audit[ident] = {
            "relation": alignment["relation"], "morphology": alignment.get("morphology"),
            "phonetic": alignment.get("phonetic"), "review_refs": sorted(group["reviews"]),
            "confidence": sorted(group["confidence"]), "occurrences": group["occurrences"],
        }
    return entries, {
        "entries": len(entries),
        "unique_forms": len({f["cs"] for e in entries for f in e["forms"]}),
        "unique_lemmas": len({e["lemma"] for e in entries}),
        "mappings": sum(len(e["forms"]) for e in entries),
        "ambiguous_lemmas": sum(n > 1 for n in Counter(e["lemma"] for e in entries).values()),
        "by_settlement": dict(sorted(Counter(
            e["settlement"] or "unknown" for e in entries
        ).items())),
        "rejections": dict(sorted(reasons.items())), "entries_audit": audit,
    }


def extract_to_directory(
    items: Sequence[Mapping[str, Any]],
    assignments: Mapping[str, Mapping[str, Any]],
    registries: Mapping[str, Mapping[str, Any]],
    output: Path,
    dictionary_clearances: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Write a new local research artifact. Distribution requires separate approval."""
    entries, audit = extract(items, assignments, registries, dictionary_clearances)
    if not entries:
        raise ValueError("no approved entries")
    output.mkdir(parents=True, exist_ok=False)
    files = {
        "attested_lexicon.jsonl": "".join(
            json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in entries
        ),
        "audit.json": json.dumps(audit, ensure_ascii=False, sort_keys=True) + "\n",
    }
    hashes = {}
    for name, content in files.items():
        data = content.encode("utf-8")
        (output / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    manifest = {"schema_version": "1.0.0", "kind": "local_research",
                "entries": len(entries), "sha256": hashes}
    (output / "manifest.json").write_bytes(
        (json.dumps(manifest, sort_keys=True) + "\n").encode("utf-8")
    )
    return manifest
