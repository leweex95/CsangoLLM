"""Assemble provisional private pairs from a checksum-bound owner review."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

from .normalize import model_text
from .review_import import anchor, digest

PROVENANCE = (
    "candidate_id", "record_id", "group_id", "split", "settlement", "source_id",
    "source_locator", "rights_ref", "lineage", "cs_raw", "cs_text", "target_origin",
    "source_origin", "method",
)


def assemble(drafts: bytes, reviews: bytes, drafts_sha256: str, reviews_sha256: str, *,
             moma_editorial_brackets: bool = False) -> tuple[list[dict], dict]:
    """Verify both inputs and preserve evidence for each provisional pair."""
    if digest(drafts) != drafts_sha256 or digest(reviews) != reviews_sha256:
        raise ValueError("input checksum differs")
    rows = [json.loads(line) for line in drafts.splitlines() if line.strip()]
    if any(row.get("split") != "train" for row in rows):
        raise ValueError("non-training draft")
    ids = [row["candidate_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate candidate")
    visible = [row for row in rows if row.get("status") == "machine_reviewed"
               and isinstance(row.get("draft"), dict) and row["draft"].get("hu")]
    decisions = json.loads(reviews)
    if not isinstance(decisions, list) or not decisions or len(decisions) > len(visible):
        raise ValueError("invalid review count")
    pairs = []
    excluded: Counter = Counter()
    for ordinal, review in enumerate(decisions, 1):
        row = visible[ordinal - 1]
        if (not isinstance(review, dict) or type(review.get("ordinal")) is not int
                or review["ordinal"] != ordinal
                or review.get("candidate_id") != row["candidate_id"]):
            raise ValueError("review order or candidate differs")
        original = row["draft"]["hu"]
        if (not isinstance(original, str)
                or review.get("original_hungarian_sha256") != digest(original.encode())):
            raise ValueError("original Hungarian checksum differs")
        if (review.get("drafts_sha256") != drafts_sha256
                or review.get("review_type") != "owner_chat"
                or review.get("linguistically_reviewed") is not False
                or review.get("independently_validated") is not False):
            raise ValueError("unsupported review provenance")
        decision = review.get("decision")
        hu = review.get("owner_hungarian")
        if decision not in ("accepted", "rejected", "uncertain") or not isinstance(hu, str):
            raise ValueError("invalid review decision")
        if decision == "accepted" and (not anchor(hu) or anchor(hu) != anchor(original)):
            raise ValueError("accepted text differs")
        if decision == "uncertain":
            excluded["uncertain"] += 1
            continue
        try:
            cs_model = model_text(
                row["cs_text"],
                editorial_brackets=moma_editorial_brackets and row["source_id"] == "moma",
            )
            hu_model = model_text(hu)
        except ValueError as exc:
            excluded[str(exc)] += 1
            continue
        if any(key not in row for key in PROVENANCE):
            raise ValueError("missing draft provenance")
        pairs.append({**{key: row[key] for key in PROVENANCE},
                      "hu_text": hu_model, "cs_model_text": cs_model,
                      "original_hungarian_sha256": review["original_hungarian_sha256"],
                      "owner_decision": decision, "review_type": "owner_chat",
                      "status": "owner_provisional", "linguistically_reviewed": False,
                      "independently_validated": False, "release_approved": False,
                      "drafts_sha256": drafts_sha256, "reviews_sha256": reviews_sha256,
                      "moma_editorial_brackets": moma_editorial_brackets})
    return pairs, {"assembled": len(pairs), "excluded": dict(excluded),
                   "independently_validated": 0, "release_approved": 0}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", required=True, type=Path)
    parser.add_argument("--reviews", required=True, type=Path)
    parser.add_argument("--drafts-sha256", required=True)
    parser.add_argument("--reviews-sha256", required=True)
    parser.add_argument("--moma-editorial-brackets", action="store_true",
                        help="opt in to verified MoMa editorial bracket handling")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be in private research storage")
    pairs, report = assemble(args.drafts.read_bytes(), args.reviews.read_bytes(),
                             args.drafts_sha256, args.reviews_sha256,
                             moma_editorial_brackets=args.moma_editorial_brackets)
    with args.output.open("x", encoding="utf-8") as stream:
        for pair in pairs:
            stream.write(json.dumps(pair, ensure_ascii=False) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
