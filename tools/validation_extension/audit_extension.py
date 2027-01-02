"""Audit proposed validation additions against local nonsealed reference fingerprints.

Inputs are JSONL rows. Each row has id, group_id, source_id, unit,
translation_review, evaluation_permission, permission_evidence,
independence_evidence and fingerprint fields. Fingerprints are SHA256 of
NFC/casefold/whitespace-normalized text, plus optional token-shingle hashes.
The custodian must prepare baseline fingerprints from authorized nonsealed
train/validation and quarantine metadata. No test payload is accepted.
"""
import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path


def fingerprint(text):
    normalized = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    return hashlib.sha256(normalized.encode()).hexdigest()


def shingles(text):
    words = " ".join(unicodedata.normalize("NFC", text).casefold().split()).split()
    return {fingerprint(" ".join(words[i:i+3])) for i in range(len(words) - 2)}


def read_rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def audit(candidates, baseline, receipt):
    if receipt.get("kind") != "nonsealed_fingerprint_inventory":
        raise ValueError("nonsealed inventory receipt required")
    if not receipt.get("complete") or not receipt.get("sha256"):
        raise ValueError("complete checksum-bound inventory required")
    if set(receipt.get("covered", [])) != {"train", "validation", "quarantine"}:
        raise ValueError("train, validation and quarantine coverage required")
    if not baseline:
        raise ValueError("nonempty baseline inventory required")
    ids, groups, sources, hashes, shingle_hashes = set(), set(), set(), set(), set()
    for row in baseline:
        ids.add(row["id"])
        groups.add(row["group_id"])
        sources.add(row["source_id"])
        hashes.update(row["fingerprints"])
        shingle_hashes.update(row.get("shingles", []))
    accepted, rejected = [], []
    for row in candidates:
        reasons = []
        for field in ("id", "group_id", "source_id", "permission_evidence",
                      "independence_evidence"):
            if not row.get(field):
                reasons.append("missing_" + field)
        if row.get("unit") != "sentence":
            reasons.append("not_sentence")
        if row.get("translation_review") != "independently_reviewed":
            reasons.append("translation_unreviewed")
        if row.get("evaluation_permission") != "allowed":
            reasons.append("evaluation_not_allowed")
        fp = row.get("fingerprints", [])
        texts = [row.get("hu"), row.get("cs_text")]
        if not all(isinstance(t, str) and t.strip() for t in texts):
            reasons.append("missing_pair")
        elif set(fp) != {fingerprint(t) for t in texts}:
            reasons.append("fingerprint_mismatch")
        computed_shingles = set().union(*(shingles(t) for t in texts if isinstance(t, str)))
        if not fp or any(not re.fullmatch(r"[a-f0-9]{64}", x) for x in fp):
            reasons.append("invalid_fingerprints")
        if row.get("id") in ids:
            reasons.append("duplicate_id")
        if row.get("group_id") in groups:
            reasons.append("group_overlap")
        if row.get("source_id") in sources:
            reasons.append("source_overlap")
        if hashes.intersection(fp):
            reasons.append("exact_overlap")
        if shingle_hashes.intersection(computed_shingles):
            reasons.append("near_overlap_review")
        if reasons:
            rejected.append({"id": row.get("id"), "reasons": sorted(set(reasons))})
        else:
            accepted.append({**row, "shingles": sorted(computed_shingles)})
            ids.add(row["id"])
            hashes.update(fp)
            shingle_hashes.update(computed_shingles)
    return accepted, rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidates", "baseline", "receipt", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
    if hashlib.sha256(args.baseline.read_bytes()).hexdigest() != receipt.get("sha256"):
        raise ValueError("inventory checksum mismatch")
    accepted, rejected = audit(read_rows(args.candidates), read_rows(args.baseline), receipt)
    # Exclusive creation preserves earlier extensions and frozen partitions.
    args.output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("extension.jsonl", accepted), ("rejected.jsonl", rejected)):
        with (args.output / name).open("x", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    extension_hash = hashlib.sha256((args.output / "extension.jsonl").read_bytes()).hexdigest()
    report = {"accepted": len(accepted), "groups": len({r["group_id"] for r in accepted}),
              "rejected": len(rejected), "baseline_sha256": receipt["sha256"],
              "extension_sha256": extension_hash,
              "sealed_test_accessed": False, "promotion_authorized": False}
    (args.output / "audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
