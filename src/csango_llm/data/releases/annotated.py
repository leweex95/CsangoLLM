"""Create a private research release from reviewed training annotations only."""

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from csango_llm.data.processing.v1_research import clean, model_text
from csango_llm.data.releases.official import EXCLUDED, SPLITS
from csango_llm.deployment import atlas_local

BASE_VERSION = "v1.1.0"


class FingerprintRequired(ValueError):
    """New text cannot be checked against the sealed test without a trusted index."""


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fingerprint(text: str) -> str:
    return model_text(clean(text)).casefold()


def records(raw: bytes) -> list[dict]:
    return [json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip()]


def release_annotations(config: dict, version: str) -> dict:
    """Overlay existing train IDs. Never decode the sealed test payload.

    New normalized text is refused without a separately verified sealed fingerprint
    index. The original release already checked its own cross-split text hashes.
    """
    atlas_local.location(config)
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    destination = Path(config["releases"]).resolve()
    assignments_path = Path(config["assignments"]).resolve()
    quarantine_path = Path(config["quarantine"]).resolve()
    if any(not p.is_relative_to(private) for p in (destination, assignments_path, quarantine_path)):
        raise ValueError("private paths required")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        raise ValueError("invalid release version")
    if tuple(map(int, version[1:].split("."))) <= tuple(map(int, BASE_VERSION[1:].split("."))):
        raise ValueError("release must follow the pinned base")
    base = destination / BASE_VERSION
    manifest_raw = (base / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    receipt = json.loads((destination / (BASE_VERSION + ".receipt.json")).read_bytes())
    if (receipt.get("sha256") != sha(manifest_raw) or receipt.get("version") != BASE_VERSION
            or manifest.get("version") != BASE_VERSION
            or manifest.get("kind") != "private_weak_research"
            or manifest.get("test_payload_accessed") is not False
            or receipt.get("counts") != manifest.get("counts")):
        raise ValueError("base receipt differs")
    payloads = {s: (base / (s + ".jsonl")).read_bytes() for s in SPLITS}
    if any(sha(payloads[s]) != manifest["sha256"][s] for s in SPLITS):
        raise ValueError("base split checksum differs")
    train = records(payloads["train"])
    validation = records(payloads["validation"])
    if (len(train) != manifest["counts"]["train"]
            or len(validation) != manifest["counts"]["validation"]):
        raise ValueError("base split counts differ")
    assignment_raw = assignments_path.read_bytes()
    assignments = records(assignment_raw)
    by_id = {r["id"]: r for r in assignments}
    quarantine = json.loads(quarantine_path.read_bytes())
    if len(by_id) != len(assignments) or quarantine.get("assignment_sha256") != sha(assignment_raw):
        raise ValueError("frozen assignments differ")
    excluded = set(quarantine["excluded_ids"])
    with atlas_local.LOCK:
        atlas, atlas_rows = atlas_local.load(config)
    rows = {r["id"]: r for r in atlas_rows}
    if len(rows) != len(atlas_rows):
        raise ValueError("duplicate annotation IDs")
    heldout = {fingerprint(r[k]) for r in validation for k in ("hu", "cs_text")}
    original = {clean(r[k]).casefold() for r in train for k in ("hu", "cs_text")}
    output, ids = [], set()
    for row in train:
        ident = row["id"]
        item = rows.get(ident)
        assignment = by_id.get(item.get("record_id", ident) if item else ident, {})
        if (ident in ids or row.get("split") != "train" or not assignment
                or assignment.get("split") != "train"
                or assignment.get("group_id") != row.get("group_id")):
            raise ValueError("frozen training identity differs")
        ids.add(ident)
        if any(ident == q or ident.startswith(q + ":")
               or assignment["id"] == q or assignment["id"].startswith(q + ":")
               for q in excluded):
            raise ValueError("quarantined training identity")
        label = atlas["entries"].get(ident, {})
        if not item or label.get("status") != "reviewed":
            output.append(row)
            continue
        if model_text(item["source"]) != model_text(row["cs_text"]):
            raise ValueError("frozen source differs")
        if EXCLUDED.intersection(label.get("tags", [])):
            continue
        text = label.get("translation")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("reviewed translation required")
        value = fingerprint(text)
        if value in heldout:
            raise ValueError("cross-split validation duplicate")
        if clean(text).casefold() not in original:
            raise FingerprintRequired("changed translation requires a sealed fingerprint index")
        output.append({**row, "hu": text})
    if not output or not validation or not manifest["counts"]["test"]:
        raise ValueError("nonempty splits required")
    raw_train = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n"
                        for r in output).encode()
    counts = {**manifest["counts"], "train": len(output)}
    hashes = {**manifest["sha256"], "train": sha(raw_train)}
    new_manifest = {**manifest, "version": version, "counts": counts, "sha256": hashes,
                    "test_payload_accessed": False, "base_manifest_sha256": sha(manifest_raw),
                    "annotation_version": atlas["version"]}
    raw_manifest = json.dumps(new_manifest, sort_keys=True).encode()
    result = {"version": version, "counts": counts, "sha256": sha(raw_manifest)}
    destination.mkdir(parents=True, exist_ok=True)
    target, receipt_path = destination / version, destination / (version + ".receipt.json")
    if target.exists() or receipt_path.exists():
        raise ValueError("release already exists")
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        stage = Path(tmp) / version
        stage.mkdir()
        (stage / "train.jsonl").write_bytes(raw_train)
        for split in ("validation", "test"):
            shutil.copyfile(base / (split + ".jsonl"), stage / (split + ".jsonl"))
            if sha((stage / (split + ".jsonl")).read_bytes()) != hashes[split]:
                raise ValueError("copied split checksum differs")
        (stage / "manifest.json").write_bytes(raw_manifest)
        stage.rename(target)
        with receipt_path.open("x", encoding="utf-8") as stream:
            json.dump(result, stream)
    return result
