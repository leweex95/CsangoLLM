"""Audit provisional B05 pairs for a private train-only research snapshot."""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.data.processing.normalize import model_text
from csango_llm.data.processing.owner_pairs import assemble

INPUTS = ("pairs", "drafts", "reviews", "manifest", "candidates", "assignments",
          "quarantine", "registry")
NORTHERN = {"Northern Csángó", "Northern Csango"}
SOURCE_CHECKS = ("language", "dialect", "role", "boundary")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lines(data: bytes) -> list[dict]:
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def source_hash(row: dict) -> str:
    return sha(json.dumps([row["cs_raw"], row["cs_text"]], ensure_ascii=False,
                          separators=(",", ":")).encode())


def review_provenance_valid(review: dict) -> bool:
    """Validate declared review provenance without certifying the translation."""
    kind = review.get("review_type")
    independent = review.get("independently_validated")
    if kind == "owner_local":
        return independent is False
    if kind == "linguist":
        qualification = review.get("qualification_ref")
        independence = review.get("independence_ref")
        return (
            isinstance(qualification, str) and bool(qualification.strip())
            and type(independent) is bool
            and (not independent or isinstance(independence, str) and bool(independence.strip()))
        )
    return False


def audit(
    inputs: dict[str, bytes], pins: dict[str, str], *,
    source_reviews: dict[str, dict] | None = None, moma_editorial_brackets: bool = False,
) -> tuple[list[dict], dict[str, Any]]:
    """Return eligible provisional rows and an aggregate audit. Never certify them."""
    if any(key not in inputs or sha(inputs[key]) != pins.get(key) for key in INPUTS):
        raise ValueError("input checksum differs")
    manifest = json.loads(inputs["manifest"])
    if (manifest.get("mode") != "research"
            or manifest["sha256"]["train/candidates.jsonl"] != pins["candidates"]):
        raise ValueError("B04 training manifest differs")
    quarantine = json.loads(inputs["quarantine"])
    if quarantine["assignment_sha256"] != pins["assignments"]:
        raise ValueError("quarantine assignment differs")
    excluded = set(quarantine["excluded_ids"])
    if not excluded or any(not isinstance(i, str) or not i for i in excluded):
        raise ValueError("invalid quarantine")
    candidates = lines(inputs["candidates"])
    if any(r.get("split") != "train" for r in candidates):
        raise ValueError("non-training candidate")
    by_id = {r["id"]: r for r in candidates}
    if len(by_id) != len(candidates):
        raise ValueError("duplicate candidate")
    assignments = lines(inputs["assignments"])  # B07 metadata only
    by_assignment = {r["id"]: r for r in assignments}
    if len(by_assignment) != len(assignments):
        raise ValueError("duplicate assignment")
    groups: dict[tuple[str, str], set[str]] = {}
    for row in assignments:
        for field in ("group_id", "document_group", "speaker_group"):
            if row.get(field):
                groups.setdefault((field, row[field]), set()).add(row["split"])
    if any(len(splits) != 1 for splits in groups.values()):
        raise ValueError("cross-split group")
    registry = json.loads(inputs["registry"])
    if check("source_registry", registry):
        raise ValueError("invalid rights registry")
    pairs = lines(inputs["pairs"])
    rebuilt, _ = assemble(inputs["drafts"], inputs["reviews"], pins["drafts"], pins["reviews"],
                          moma_editorial_brackets=moma_editorial_brackets)
    if pairs != rebuilt:
        raise ValueError("provisional pair reconstruction differs")
    reasons: Counter = Counter()
    accepted = []
    seen_ids: set[str] = set()
    seen_targets: set[str] = set()
    reviews = source_reviews or {}
    for pair in pairs:
        ident = pair["candidate_id"]
        if ident in seen_ids:
            raise ValueError("duplicate pair")
        seen_ids.add(ident)
        candidate = by_id.get(ident)
        assignment = by_assignment.get(pair["record_id"])
        if not candidate or not assignment or assignment["split"] != "train":
            reasons["missing_train_join"] += 1
            continue
        fields = ("record_id", "group_id", "source_id", "source_locator", "rights_ref",
                  "cs_raw", "cs_text", "lineage", "split", "settlement")
        if (any(pair.get(k) != candidate.get(k) for k in fields)
                or assignment["group_id"] != pair["group_id"]
                or any(assignment.get(k) != candidate.get(k) for k in
                       ("source_id", "source_locator", "rights_ref", "document_group",
                        "speaker_group"))):
            raise ValueError("source provenance differs")
        refs = [ident, pair["record_id"], *pair["lineage"]]
        if any(ref == q or ref.startswith(q + ":") for ref in refs for q in excluded):
            reasons["quarantined"] += 1
            continue
        # Registry ID binds the source and rights reference. Individual source
        # locators identify transcript slices and need not equal the registry URL.
        if (registry["id"] != pair["rights_ref"] or registry["id"] != pair["source_id"]
                or any(registry["rights"][action]["value"] != "allowed"
                       or not registry["rights"][action].get("evidence")
                       or not registry["rights"][action].get("evidence_date")
                       for action in ("store", "train"))):
            reasons["rights_unverified"] += 1
            continue
        if (pair["status"] != "owner_provisional" or pair["source_origin"] != "synthetic"
                or pair["target_origin"] != "attested" or pair["release_approved"] is not False
                or pair["independently_validated"] is not False
                or candidate.get("provenance_type") != "attested"):
            reasons["invalid_origin_status"] += 1
            continue
        review = reviews.get(ident, {})
        quality_review = None
        if (candidate.get("flags") or candidate.get("quality_status") != "accepted"
                or not candidate.get("language")
                or candidate.get("dialect") not in NORTHERN):
            checks = review.get("checks")
            if (review.get("status") != "accepted"
                    or not isinstance(review.get("review_ref"), str)
                    or not review["review_ref"].strip()
                    or review.get("source_sha256") != source_hash(candidate)
                    or review.get("language") != "Hungarian"
                    or review.get("dialect") not in NORTHERN
                    or not review_provenance_valid(review)
                    or not isinstance(checks, dict) or set(checks) != set(SOURCE_CHECKS)
                    or any(checks[k] is not True for k in SOURCE_CHECKS)):
                reasons["source_quality_unresolved"] += 1
                continue
            quality_review = {key: review[key] for key in
                              ("status", "review_ref", "source_sha256", "language", "dialect",
                               "review_type", "independently_validated", "checks")}
            for key in ("qualification_ref", "independence_ref"):
                if key in review:
                    quality_review[key] = review[key]
        try:
            cs = model_text(
                candidate["cs_text"],
                editorial_brackets=moma_editorial_brackets and pair["source_id"] == "moma",
            )
            hu = model_text(pair["hu_text"])
        except ValueError:
            reasons["unverified_brackets"] += 1
            continue
        if cs != pair["cs_model_text"]:
            raise ValueError("normalized target differs")
        key = cs.casefold()
        if key in seen_targets:
            reasons["duplicate_text"] += 1
            continue
        seen_targets.add(key)
        accepted.append(pair | {"hu_text": hu, "cs_model_text": cs,
                                "document_group": candidate.get("document_group"),
                                "speaker_group": candidate.get("speaker_group"),
                                "normalization_version": candidate.get("normalization_version"),
                                "source_quality_review": quality_review,
                                "language": (quality_review or candidate)["language"],
                                "dialect": (quality_review or candidate)["dialect"],
                                "source_sha256": source_hash(candidate),
                                "snapshot_kind": "private_provisional_research"})
    report = {
        "kind": "private_provisional_research", "input_pairs": len(pairs),
        "counts": {"train": len(accepted),
        "validation": 0, "test": 0}, "excluded": dict(sorted(reasons.items())),
        "by_settlement": dict(sorted(Counter(p["settlement"] for p in accepted).items())),
        "by_source": dict(sorted(Counter(p["source_id"] for p in accepted).items())),
        "groups": len({p["group_id"] for p in accepted}),
        "unique_target_words": len({w for p in accepted for w in p["cs_model_text"].split()}),
        "target_word_lengths": sorted(len(p["cs_model_text"].split()) for p in accepted),
        "input_sha256": {key: pins[key] for key in INPUTS},
        "authentic_release": False, "independent_validation": False,
        "source_origin": "synthetic", "target_origin": "attested",
        "source_reviews_sha256": sha(json.dumps(reviews, sort_keys=True, ensure_ascii=False,
                                                 separators=(",", ":")).encode()),
        "held_out_payloads_accessed": False,
    }
    return accepted, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True,
                        help="private JSON with inputs (paths), sha256 and optional source_reviews")
    parser.add_argument("--output", type=Path, help="new private directory for eligible rows")
    parser.add_argument("--moma-editorial-brackets", action="store_true")
    args = parser.parse_args()
    spec = json.loads(args.spec.read_bytes())
    inputs = {key: Path(spec["inputs"][key]).read_bytes() for key in INPUTS}
    rows, report = audit(inputs, spec["sha256"], source_reviews=spec.get("source_reviews"),
                         moma_editorial_brackets=args.moma_editorial_brackets)
    if args.output:
        private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
        if not args.output.resolve().is_relative_to(private) or not rows:
            parser.error("nonempty eligible rows and private output path required")
        args.output.mkdir(parents=True, exist_ok=False)
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
        (args.output / "research_train.jsonl").write_bytes(data)
        report["train_sha256"] = sha(data)
        (args.output / "research_manifest.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(json.dumps({k: report[k] for k in ("kind", "counts", "excluded",
                                            "authentic_release", "independent_validation")}))


if __name__ == "__main__":
    main()
