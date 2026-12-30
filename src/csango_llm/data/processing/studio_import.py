"""Convert explicit studio decisions for existing B05 screened drafts into private reviews."""

import argparse
import json
import os
import re
from pathlib import Path

from .normalize import model_text
from .review_import import anchor, digest

SHA = re.compile(r"[0-9a-f]{64}")


def convert(drafts: bytes, studio: bytes, sidecar: bytes, config: bytes, *,
            pins: dict[str, str], source_manifest_sha256: str,
            moma_editorial_brackets: bool = False) -> list[dict]:
    """Bind explicit owner decisions to existing screened drafts, never to studio status alone."""
    inputs = {"drafts": drafts, "studio": studio, "sidecar": sidecar, "config": config}
    if set(pins) != set(inputs) or any(digest(data) != pins[k] for k, data in inputs.items()):
        raise ValueError("input checksum differs")
    rows = [json.loads(line) for line in drafts.splitlines() if line.strip()]
    if any(r.get("split") != "train" for r in rows):
        raise ValueError("non-training draft")
    ids = [r["candidate_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate candidate")
    visible = [r for r in rows if r.get("status") == "machine_reviewed"
               and isinstance(r.get("draft"), dict) and r["draft"].get("hu")]
    cfg = json.loads(config)
    if (cfg.get("version") is None or any(not isinstance(cfg.get(k), str)
            or not SHA.fullmatch(cfg[k]) for k in
            ("model_sha256", "runtime_sha256", "source_manifest_sha256"))
            or cfg.get("source_manifest_sha256") != source_manifest_sha256
            or cfg.get("moma_editorial_brackets", False) is not moma_editorial_brackets):
        raise ValueError("invalid pinned model configuration")
    export = json.loads(studio)
    if not isinstance(export, dict) or set(export) != {"version", "lexicon", "entries", "history"}:
        raise ValueError("invalid studio export")
    if not isinstance(export["lexicon"], list) or not isinstance(export["entries"], dict):
        raise ValueError("invalid studio entries")
    lex = {}
    for item in export["lexicon"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in lex:
            raise ValueError("invalid or duplicate studio ID")
        lex[item["id"]] = item
    decisions = json.loads(sidecar)
    required = {"schema_version", "drafts_sha256", "studio_sha256", "config_sha256",
                "reviewer_code", "review_type", "independently_validated", "entries"}
    if (not isinstance(decisions, dict) or set(decisions) != required
            or decisions["schema_version"] != "1.0.0"
            or decisions["drafts_sha256"] != pins["drafts"]
            or decisions["studio_sha256"] != pins["studio"]
            or decisions["config_sha256"] != pins["config"]
            or decisions["reviewer_code"] != "owner" or decisions["review_type"] != "owner_studio"
            or decisions["independently_validated"] is not False):
        raise ValueError("invalid studio review provenance")
    entries = decisions["entries"]
    if not isinstance(entries, list) or not entries or len(entries) > len(visible):
        raise ValueError("invalid review count")
    result = []
    for ordinal, entry in enumerate(entries, 1):
        row = visible[ordinal - 1]
        ident = row["candidate_id"]
        if (not isinstance(entry, dict)
                or set(entry) != {"candidate_id", "ordinal", "decision",
                                  "evidence_ref", "decision_basis"}
                or type(entry["ordinal"]) is not int or entry["ordinal"] != ordinal
                or entry["candidate_id"] != ident
                or entry["decision"] not in ("accepted", "corrected")
                or entry["decision_basis"] != "individual_human_review"
                or not isinstance(entry["evidence_ref"], str) or not entry["evidence_ref"].strip()):
            raise ValueError("invalid explicit decision or order")
        if (row.get("method") != cfg["version"] or row.get("source_origin") != "synthetic"
                or row.get("target_origin") != "attested"
                or row.get("linguistically_reviewed") is not False
                or row.get("independently_validated") is not False):
            raise ValueError("unsupported draft origin")
        item, review = lex.get(ident), export["entries"].get(ident)
        if (not isinstance(item, dict) or not isinstance(review, dict)
                or review.get("status") != "reviewed" or review.get("tags") != []):
            raise ValueError("entry not reviewed or has exclusion tags")
        source = model_text(row["cs_text"], editorial_brackets=moma_editorial_brackets
                            and row.get("source_id") == "moma")
        if item.get("source") != source:
            raise ValueError("studio source differs from draft")
        original, hu = row["draft"]["hu"], review.get("translation")
        if not isinstance(original, str) or not isinstance(hu, str):
            raise ValueError("invalid Hungarian text")
        hu = model_text(hu)
        same = bool(anchor(hu)) and anchor(hu) == anchor(original)
        if (entry["decision"] == "accepted") != same:
            raise ValueError("decision disagrees with original text")
        result.append({"candidate_id": ident, "ordinal": ordinal,
                       "drafts_sha256": pins["drafts"], "decision": entry["decision"],
                       "owner_hungarian": hu,
                       "original_hungarian_sha256": digest(original.encode()),
                       "review_type": "owner_studio", "linguistically_reviewed": False,
                       "independently_validated": False,
                       "studio_evidence": {"reviewer_code": "owner",
                            "evidence_ref": entry["evidence_ref"],
                            "studio_sha256": pins["studio"], "sidecar_sha256": pins["sidecar"],
                            "config_sha256": pins["config"], "model_sha256": cfg["model_sha256"]}})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("drafts", "studio", "sidecar", "config"):
        parser.add_argument("--" + key, required=True, type=Path)
        parser.add_argument("--" + key + "-sha256", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--moma-editorial-brackets", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be in private research storage")
    keys = ("drafts", "studio", "sidecar", "config")
    result = convert(*(getattr(args, k).read_bytes() for k in keys),
                     pins={k: getattr(args, k + "_sha256") for k in keys},
                     source_manifest_sha256=args.source_manifest_sha256,
                     moma_editorial_brackets=args.moma_editorial_brackets)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print(json.dumps({"imported": len(result), "independently_validated": 0}))


if __name__ == "__main__":
    main()
