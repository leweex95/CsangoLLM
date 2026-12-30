"""Import owner-authorized weak prelabels without changing frozen partitions.

The normal API cannot return test rows. A separate local sealing command checks
test data against a pinned train/validation snapshot and returns only a receipt.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path

from csango_llm.data.processing.v1_research import clean, jsonl, model_text, sha

EXCLUDED_QC = {"romanian_candidate", "rejected", "discarded", "administrative", "unintelligible"}


def _prepare(
    prelabels: list[dict],
    candidates: list[dict],
    assignments: list[dict],
    quarantine: dict,
    registry: dict,
    *,
    split: str,
    owner_authorized: bool,
) -> tuple[list[dict], dict]:
    if owner_authorized is not True:
        raise ValueError("owner authorization required")
    if split not in ("train", "validation", "test"):
        raise ValueError("invalid split")
    if registry.get("id") != "moma" or any(
        registry.get("rights", {}).get(k, {}).get("value") != "allowed"
        or not registry["rights"][k].get("evidence")
        or not registry["rights"][k].get("evidence_date")
        for k in ("store", "train" if split == "train" else "evaluate")
    ):
        raise ValueError("local research rights required")
    by_id = {r["id"]: r for r in candidates}
    by_assignment = {r["id"]: r for r in assignments}
    if len(by_id) != len(candidates) or len(by_assignment) != len(assignments):
        raise ValueError("duplicate IDs")
    if any(r["split"] != split for r in candidates):
        raise ValueError("candidate split differs")
    groups: dict[tuple[str, str], str] = {}
    for row in assignments:
        for field in ("group_id", "document_group", "speaker_group"):
            value = row.get(field)
            if value and groups.setdefault((field, value), row["split"]) != row["split"]:
                raise ValueError("cross-split group")
    excluded = set(quarantine["excluded_ids"])
    if not excluded:
        raise ValueError("missing quarantine")
    results, reasons, seen_ids, seen_text = [], Counter(), set(), set()
    for label in prelabels:
        ident = label["id"]
        if ident in seen_ids:
            raise ValueError("duplicate prelabel")
        seen_ids.add(ident)
        row = by_id.get(ident)
        if not row:
            raise ValueError("unknown prelabel candidate")
        if any(label.get(k) != row.get(k) for k in ("record_id", "group_id", "split")):
            raise ValueError("prelabel provenance differs")
        assignment = by_assignment.get(row["record_id"])
        if (not assignment or assignment["split"] != split or any(
            assignment.get(k) != row.get(k) for k in
            ("group_id", "document_group", "speaker_group", "source_id", "source_locator",
             "rights_ref")
        )):
            raise ValueError("frozen assignment mismatch")
        if row["source_id"] != "moma" or row["rights_ref"] != "moma":
            raise ValueError("unexpected source")
        if any(ref == q or ref.startswith(q + ":")
               for ref in [ident, row["record_id"], *row["lineage"]] for q in excluded):
            reasons["quarantined"] += 1
            continue
        tags = label.get("tags")
        if (not isinstance(tags, list) or any(tag != "auto_labeled" for tag in tags)
                or label.get("status") not in ("pending", "proposed", "reviewed")
                or label.get("qc_decision") in EXCLUDED_QC):
            reasons["excluded_qc"] += 1
            continue
        if type(label.get("uncertain")) is not bool:
            raise ValueError("invalid uncertainty flag")
        source, translation = label.get("source"), label.get("translation")
        if not isinstance(source, str) or not isinstance(translation, str):
            reasons["empty_or_invalid"] += 1
            continue
        try:
            cs = model_text(row["cs_text"])
            if model_text(source) != cs:
                reasons["source_mismatch"] += 1
                continue
            hu = clean(translation)
            if not any(c.isalpha() for c in hu) or "[" in hu or "]" in hu:
                raise ValueError("invalid translation")
        except ValueError:
            reasons["ambiguous_text"] += 1
            continue
        if cs.casefold() in seen_text:
            reasons["duplicate_text"] += 1
            continue
        seen_text.add(cs.casefold())
        results.append({
            "id": ident, "group_id": row["group_id"], "split": split,
            "hu": hu, "cs_text": cs, "source_origin": "synthetic",
            "target_origin": "attested", "label_strength": "weak",
            "model_uncertain": label["uncertain"],
            "review_basis": "owner_directed_auto_accept", "independently_validated": False,
        })
    return results, {"count": len(results), "excluded": dict(reasons),
                     "independent_validation": False}


def prepare_prelabels(
    prelabels: list[dict],
    candidates: list[dict],
    assignments: list[dict],
    quarantine: dict,
    registry: dict,
    *,
    split: str,
    owner_authorized: bool,
) -> tuple[list[dict], dict]:
    """Prepare train or validation rows. Test rows can only be sealed separately."""
    if split not in ("train", "validation"):
        raise ValueError("test requires the separate sealing command")
    return _prepare(prelabels, candidates, assignments, quarantine, registry,
                    split=split, owner_authorized=owner_authorized)


def encode(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()


def seal_test(
    paths: dict[str, Path], output: Path, *, manifest_sha256: str,
    quarantine_sha256: str, prelabels_sha256: str, reference_manifest_sha256: str,
    owner_authorized: bool,
) -> dict:
    """Seal once in private storage. Return only counts and hashes, never test rows."""
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if owner_authorized is not True or not output.resolve().is_relative_to(root):
        raise ValueError("private authorized output required")
    names = ("prelabels", "candidates", "assignments", "quarantine", "registry", "manifest",
             "reference_manifest", "reference_train", "reference_validation")
    if set(paths) != set(names) or any(
        not p.resolve().is_relative_to(root) for p in paths.values()
    ):
        raise ValueError("private inputs required")
    data = {k: paths[k].read_bytes() for k in names}
    if (sha(data["manifest"]) != manifest_sha256
            or sha(data["quarantine"]) != quarantine_sha256
            or sha(data["prelabels"]) != prelabels_sha256
            or sha(data["reference_manifest"]) != reference_manifest_sha256):
        raise ValueError("pinned metadata differs")
    manifest = json.loads(data["manifest"])
    quarantine = json.loads(data["quarantine"])
    reference = json.loads(data["reference_manifest"])
    if (manifest.get("mode") != "research"
            or manifest["sha256"]["test/candidates.jsonl"] != sha(data["candidates"])
            or quarantine["assignment_sha256"] != sha(data["assignments"])
            or reference["assignment_sha256"] != sha(data["assignments"])
            or reference["quarantine_sha256"] != quarantine_sha256):
        raise ValueError("frozen input mismatch")
    reference_rows = []
    for split in ("train", "validation"):
        key = "reference_" + split
        if reference["sha256"][split] != sha(data[key]):
            raise ValueError("reference snapshot checksum differs")
        rows = jsonl(data[key])
        if any(r["split"] != split for r in rows):
            raise ValueError("reference split differs")
        reference_rows.extend(rows)
    rows, report = _prepare(
        jsonl(data["prelabels"]), jsonl(data["candidates"]), jsonl(data["assignments"]),
        quarantine, json.loads(data["registry"]), split="test", owner_authorized=True,
    )
    if not rows:
        raise ValueError("no eligible test pairs")
    ref_ids = {r["id"] for r in reference_rows}
    ref_groups = {r["group_id"] for r in reference_rows}
    ref_text = {clean(r[k]).casefold() for r in reference_rows for k in ("hu", "cs_text")}
    if any(r["id"] in ref_ids or r["group_id"] in ref_groups
           or any(clean(r[k]).casefold() in ref_text for k in ("hu", "cs_text")) for r in rows):
        raise ValueError("test overlaps development snapshot")
    sealed = encode(rows)
    receipt = {"schema_version": "1.0.0", "kind": "sealed_private_test",
               "count": len(rows), "sha256": sha(sealed),
               "input_sha256": {k: sha(v) for k, v in data.items()},
               "label_strength": "weak", "independent_validation": False,
               "selection_allowed": False, "excluded": report["excluded"]}
    output.mkdir(parents=True, exist_ok=False)
    (output / "test.jsonl").write_bytes(sealed)
    (output / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description="Seal private weakly labeled test data once.")
    sub = parser.add_subparsers(dest="command", required=True)
    seal = sub.add_parser("seal-test")
    for name in ("prelabels", "candidates", "assignments", "quarantine", "registry", "manifest",
                 "reference-manifest", "reference-train", "reference-validation", "output"):
        seal.add_argument("--" + name, required=True, type=Path)
    for name in ("manifest", "quarantine", "prelabels", "reference-manifest"):
        seal.add_argument("--" + name + "-sha256", required=True)
    seal.add_argument("--owner-authorized", action="store_true", required=True)
    args = parser.parse_args()
    names = ("prelabels", "candidates", "assignments", "quarantine", "registry", "manifest",
             "reference_manifest", "reference_train", "reference_validation")
    try:
        receipt = seal_test(
            {k: getattr(args, k) for k in names}, args.output,
            manifest_sha256=args.manifest_sha256, quarantine_sha256=args.quarantine_sha256,
            prelabels_sha256=args.prelabels_sha256,
            reference_manifest_sha256=args.reference_manifest_sha256,
            owner_authorized=args.owner_authorized,
        )
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(2, "Could not seal test data. Check private inputs and pinned metadata.\n")
    print(json.dumps({"count": receipt["count"], "kind": receipt["kind"]}))


if __name__ == "__main__":
    main()
