"""Prepare an explicitly weakly supervised, private V1 research training snapshot."""

import argparse
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def model_text(text: str) -> str:
    """Remove standalone MoMa editorial additions, rejecting ambiguous brackets."""
    text = clean(text)
    if re.search(r"\\[\[\]]|[\w\u0300-\u036f]\[|\][\w\u0300-\u036f]", text):
        raise ValueError("ambiguous brackets")
    text = re.sub(r"\s*\[[^\[\]]*\](?=[,.;:!?])", "", text)
    text = re.sub(r"\[[^\[\]]*\]", " ", text)
    if "[" in text or "]" in text or not clean(text):
        raise ValueError("ambiguous brackets")
    text = text.replace("|", " ")
    text = re.sub(r"(?<![\w\u0300-\u036f])ə(?![\w\u0300-\u036f])", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", clean(text))
    if not any(c.isalpha() for c in text):
        raise ValueError("empty model text")
    return text


def anchor(text: str) -> str:
    """Compare the studio source to the frozen candidate after editorial removal."""
    return clean(re.sub(r"\[[^\[\]]*\]", "", text)).casefold()


def jsonl(data: bytes) -> list[dict]:
    return [json.loads(line) for line in data.decode("utf-8-sig").splitlines() if line.strip()]


def prepare(
    studio: dict,
    candidates: list[dict],
    assignments: list[dict],
    quarantine: dict,
    registry: dict,
    *,
    split: str = "train",
) -> tuple[list[dict], dict]:
    """Prepare a named research split. Test data is never accepted."""
    if split not in ("train", "validation"):
        raise ValueError("only train and validation are permitted")
    if registry.get("id") != "moma" or any(
        registry.get("rights", {}).get(k, {}).get("value") != "allowed"
        or not registry["rights"][k].get("evidence")
        or not registry["rights"][k].get("evidence_date")
        for k in ("store", "train" if split == "train" else "evaluate")
    ):
        raise ValueError("local MoMa research rights required")
    by_id = {r["id"]: r for r in candidates}
    by_assignment = {r["id"]: r for r in assignments}
    if len(by_id) != len(candidates) or len(by_assignment) != len(assignments):
        raise ValueError("duplicate IDs")
    if any(r["split"] != split for r in candidates):
        raise ValueError("candidate split differs")
    groups = {}
    for row in assignments:
        for field in ("group_id", "document_group", "speaker_group"):
            if row.get(field):
                groups.setdefault((field, row[field]), set()).add(row["split"])
    if any(len(splits) > 1 for splits in groups.values()):
        raise ValueError("cross-split group")
    excluded = set(quarantine["excluded_ids"])
    if not excluded:
        raise ValueError("missing quarantine")
    results, reasons, seen_ids, seen_text = [], Counter(), set(), set()
    for item in studio["lexicon"]:
        ident = item["id"]
        if ident in seen_ids:
            raise ValueError("duplicate studio ID")
        seen_ids.add(ident)
        row = by_id.get(ident)
        review = studio["entries"].get(ident, {})
        if not row:
            reasons["not_training_candidate"] += 1
            continue
        assignment = by_assignment.get(row["record_id"])
        if (
            not assignment
            or assignment["split"] != split
            or any(
                assignment.get(k) != row.get(k)
                for k in (
                    "group_id",
                    "document_group",
                    "speaker_group",
                    "source_id",
                    "source_locator",
                    "rights_ref",
                )
            )
        ):
            raise ValueError("frozen assignment mismatch")
        if row["source_id"] != "moma" or row["rights_ref"] != "moma":
            raise ValueError("unexpected source")
        if any(
            ref == q or ref.startswith(q + ":")
            for ref in [ident, row["record_id"], *row["lineage"]]
            for q in excluded
        ):
            reasons["quarantined"] += 1
            continue
        if anchor(item["source"]) != anchor(row["cs_text"]):
            reasons["source_mismatch"] += 1
            continue
        if review.get("status") != "reviewed" or review.get("tags"):
            reasons["pending_or_tagged"] += 1
            continue
        if review.get("qc_decision") in {"romanian_candidate", "rejected", "discarded"}:
            reasons["qc_excluded"] += 1
            continue
        try:
            cs = model_text(row["cs_text"])
            hu = clean(review.get("translation") or "")
            if not hu or "[" in hu or "]" in hu:
                raise ValueError("invalid translation")
        except ValueError:
            reasons["ambiguous_text"] += 1
            continue
        if cs.casefold() in seen_text:
            reasons["duplicate_text"] += 1
            continue
        seen_text.add(cs.casefold())
        results.append(
            {
                "id": ident,
                "group_id": row["group_id"],
                "split": split,
                "hu": hu,
                "cs_text": cs,
                "source_origin": "synthetic",
                "target_origin": "attested",
                "label_strength": "weak",
                "model_uncertain": bool(review.get("model_uncertain")),
                "review_basis": review.get("review_basis", "unknown"),
            }
        )
    return results, {
        "count": len(results),
        "excluded": dict(reasons),
        "independent_validation": False,
        "held_out_payloads_accessed": split == "validation",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("studio", "candidates", "manifest", "assignments", "quarantine", "registry"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be under private research storage")
    data = {
        k: getattr(args, k).read_bytes()
        for k in ("studio", "candidates", "manifest", "assignments", "quarantine", "registry")
    }

    def decode(k):
        return json.loads(data[k].decode("utf-8-sig"))

    manifest, quarantine = decode("manifest"), decode("quarantine")
    if (
        manifest["mode"] != "research"
        or manifest["sha256"]["train/candidates.jsonl"] != sha(data["candidates"])
        or quarantine["assignment_sha256"] != sha(data["assignments"])
    ):
        raise ValueError("frozen input checksum mismatch")
    rows, report = prepare(
        decode("studio"),
        jsonl(data["candidates"]),
        jsonl(data["assignments"]),
        quarantine,
        decode("registry"),
    )
    if not rows:
        raise ValueError("no eligible rows")
    output = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
    report.update(
        {
            "kind": "private_weak_research",
            "sha256": {k: sha(v) for k, v in data.items()},
            "train_sha256": sha(output),
        }
    )
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "train.jsonl").write_bytes(output)
    (args.output / "manifest.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: report[k] for k in ("count", "excluded")}))


if __name__ == "__main__":
    main()
