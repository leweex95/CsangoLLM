"""Import a verified private owner review without claiming independent validation."""

import argparse
import hashlib
import json
import os
import unicodedata
from pathlib import Path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def anchor(text: str) -> str:
    """Ignore punctuation and whitespace differences when checking accepted anchors."""
    text = unicodedata.normalize("NFC", text)
    return " ".join("".join(" " if unicodedata.category(c).startswith("P") else c
                            for c in text).split())


def import_reviews(draft_bytes: bytes, mapped: dict, expected_sha256: str) -> list[dict]:
    if digest(draft_bytes) != expected_sha256 or mapped.get("drafts_sha256") != expected_sha256:
        raise ValueError("draft checksum differs")
    if (mapped.get("reviewer_code") != "owner" or mapped.get("review_type") != "owner_chat"
            or mapped.get("independent_validation") is not False
            or mapped.get("mapping") != "viewer_filtered_file_order_verified_by_accepted_text"):
        raise ValueError("unsupported review provenance")
    drafts = [json.loads(line) for line in draft_bytes.splitlines() if line.strip()]
    if any(row.get("split") != "train" for row in drafts):
        raise ValueError("non-training draft")
    ids = [row["candidate_id"] for row in drafts]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate candidate")
    visible = [row for row in drafts if row.get("status") == "machine_reviewed"
               and isinstance(row.get("draft"), dict) and row["draft"].get("hu")]
    entries = mapped.get("entries")
    if not isinstance(entries, list) or not entries or len(entries) > len(visible):
        raise ValueError("invalid review count")
    result = []
    accepted = 0
    for ordinal, entry in enumerate(entries, 1):
        row = visible[ordinal - 1]
        if (not isinstance(entry, dict) or type(entry.get("ordinal")) is not int
                or entry["ordinal"] != ordinal or entry.get("candidate_id") != row["candidate_id"]):
            raise ValueError("review order or candidate differs")
        decision, hu = entry.get("decision"), entry.get("hungarian")
        if decision not in ("accepted", "rejected", "uncertain") or not isinstance(hu, str):
            raise ValueError("invalid review decision")
        if not hu.strip():
            raise ValueError("empty review text")
        if decision == "accepted":
            if not anchor(hu) or anchor(hu) != anchor(row["draft"]["hu"]):
                raise ValueError("accepted text differs")
            accepted += 1
        result.append({"candidate_id": row["candidate_id"], "ordinal": ordinal,
                       "drafts_sha256": expected_sha256,
                       "decision": decision, "owner_hungarian": hu,
                       "original_hungarian_sha256": digest(row["draft"]["hu"].encode()),
                       "review_type": "owner_chat", "linguistically_reviewed": False,
                       "independently_validated": False})
    if not accepted:
        raise ValueError("accepted text anchors required")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", required=True, type=Path)
    parser.add_argument("--mapped", required=True, type=Path)
    parser.add_argument("--drafts-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be in private research storage")
    result = import_reviews(args.drafts.read_bytes(), json.loads(args.mapped.read_bytes()),
                            args.drafts_sha256)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"imported": len(result), "independently_validated": 0}))


if __name__ == "__main__":
    main()
