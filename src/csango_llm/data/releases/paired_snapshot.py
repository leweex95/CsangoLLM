"""Version private paired research snapshots without opening the test payload."""

import argparse
import json
import os
import re
from pathlib import Path

from csango_llm.data.processing.v1_research import clean, jsonl, prepare, sha


def encode(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()


def build(
    inputs: dict[str, bytes],
    version: str,
    quarantine_sha256: str,
    previous: dict[str, bytes] | None = None,
) -> tuple[dict[str, bytes], dict]:
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("use a semantic dataset version")
    manifest = json.loads(inputs["manifest"])
    quarantine = json.loads(inputs["quarantine"])
    if (
        manifest.get("mode") != "research"
        or sha(inputs["quarantine"]) != quarantine_sha256
        or quarantine["assignment_sha256"] != sha(inputs["assignments"])
    ):
        raise ValueError("frozen metadata checksum differs")
    assignments = jsonl(inputs["assignments"])  # metadata only
    registry = json.loads(inputs["registry"])
    outputs, excluded = {}, {}
    seen_ids, seen_groups, seen_text = set(), set(), set()
    for split in ("train", "validation"):
        if split == "validation" and "validation_studio" not in inputs:
            outputs[split] = b""
            excluded[split] = {}
            continue
        data = inputs[split + "_candidates"]
        if sha(data) != manifest["sha256"][split + "/candidates.jsonl"]:
            raise ValueError("candidate checksum differs")
        candidates = jsonl(data)
        studio = json.loads(inputs[split + "_studio"])
        ids = {r["id"] for r in candidates}
        studio_ids = [r["id"] for r in studio["lexicon"]]
        if (
            len(studio_ids) != len(set(studio_ids))
            or set(studio_ids) - ids
            or set(studio["entries"]) - set(studio_ids)
        ):
            raise ValueError("studio contains unknown or duplicate IDs for this split")
        rows, receipt = prepare(studio, candidates, assignments, quarantine, registry, split=split)
        groups = {r["group_id"] for r in rows}
        texts = {clean(r[k]).casefold() for r in rows for k in ("hu", "cs_text")}
        row_ids = {r["id"] for r in rows}
        if seen_ids & row_ids or seen_groups & groups or seen_text & texts:
            raise ValueError("cross-split ID, group or text overlap")
        seen_ids.update(row_ids)
        seen_groups.update(groups)
        seen_text.update(texts)
        outputs[split] = encode(rows)
        excluded[split] = receipt["excluded"]
    hashes = {split: sha(data) for split, data in outputs.items()}
    delta = None
    if previous:
        old_manifest = json.loads(previous["manifest"])
        if tuple(map(int, old_manifest["version"][1:].split("."))) >= tuple(
            map(int, version[1:].split("."))
        ):
            raise ValueError("increasing version required")
        if (
            old_manifest["assignment_sha256"] != sha(inputs["assignments"])
            or old_manifest["quarantine_sha256"] != quarantine_sha256
        ):
            if not {"assignments", "quarantine"} <= previous.keys():
                raise ValueError("prior frozen metadata required for append")
            if (
                sha(previous["assignments"]) != old_manifest["assignment_sha256"]
                or sha(previous["quarantine"]) != old_manifest["quarantine_sha256"]
            ):
                raise ValueError("prior frozen metadata checksum differs")
            old_rows = {r["id"]: r for r in jsonl(previous["assignments"])}
            new_rows = {r["id"]: r for r in assignments}
            old_excluded = set(json.loads(previous["quarantine"])["excluded_ids"])
            if any(new_rows.get(k) != v for k, v in old_rows.items()) or not old_excluded <= set(
                quarantine["excluded_ids"]
            ):
                raise ValueError("frozen assignments or quarantine changed")
        delta = {}
        for split in ("train", "validation"):
            old = previous[split]
            if sha(old) != old_manifest["sha256"][split]:
                raise ValueError("previous snapshot checksum differs")
            before = {r["id"]: r for r in jsonl(old)}
            after = {r["id"]: r for r in jsonl(outputs[split])}
            delta[split] = {
                "added": len(after.keys() - before.keys()),
                "removed": len(before.keys() - after.keys()),
                "changed": sum(before[k] != after[k] for k in before.keys() & after.keys()),
            }
    receipt = {
        "schema_version": "1.0.0",
        "version": version,
        "kind": "private_weak_research",
        "sha256": hashes,
        "input_sha256": {k: sha(v) for k, v in sorted(inputs.items())},
        "assignment_sha256": sha(inputs["assignments"]),
        "quarantine_sha256": quarantine_sha256,
        "counts": {k: len(jsonl(v)) for k, v in outputs.items()},
        "excluded": excluded,
        "delta": delta,
        "test_payload_accessed": False,
        "validation_paired": bool(outputs["validation"]),
        "label_strength": "weak",
        "independent_validation": False,
    }
    return outputs, receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "manifest",
        "assignments",
        "quarantine",
        "registry",
        "train-studio",
        "train-candidates",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--validation-studio", type=Path)
    parser.add_argument("--validation-candidates", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--previous-assignments", type=Path)
    parser.add_argument("--previous-quarantine", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--quarantine-sha256", required=True)
    args = parser.parse_args()
    if bool(args.validation_studio) != bool(args.validation_candidates):
        parser.error("validation studio and candidates must be provided together")
    if bool(args.previous_assignments) != bool(args.previous_quarantine):
        parser.error("previous assignment and quarantine must be provided together")
    if args.previous_assignments and not args.previous:
        parser.error("previous metadata requires a previous snapshot")
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(root):
        parser.error("output must be under private research storage")
    names = (
        "manifest",
        "assignments",
        "quarantine",
        "registry",
        "train_studio",
        "train_candidates",
        "validation_studio",
        "validation_candidates",
    )
    inputs = {k: getattr(args, k).read_bytes() for k in names if getattr(args, k) is not None}
    previous = None
    if args.previous:
        previous = {
            "manifest": (args.previous / "manifest.json").read_bytes(),
            **{s: (args.previous / (s + ".jsonl")).read_bytes() for s in ("train", "validation")},
        }
        if args.previous_assignments and args.previous_quarantine:
            previous["assignments"] = args.previous_assignments.read_bytes()
            previous["quarantine"] = args.previous_quarantine.read_bytes()
    outputs, receipt = build(inputs, args.version, args.quarantine_sha256, previous)
    args.output.mkdir(parents=True, exist_ok=False)
    for split, data in outputs.items():
        (args.output / (split + ".jsonl")).write_bytes(data)
    (args.output / "manifest.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"version": args.version, "counts": receipt["counts"]}))


if __name__ == "__main__":
    main()
