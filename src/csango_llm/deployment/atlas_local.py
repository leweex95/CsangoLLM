"""Private, revisioned annotation storage for the loopback console."""

import copy
import hashlib
import json
import os
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from csango_llm.deployment.local import atomic

TAGS = {"romanian", "non_original", "low_value", "unintelligible", "auto_labeled"}
LOCK = threading.Lock()


def location(config):
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    folder = Path(config["snapshot"]).resolve().parent
    if not folder.is_relative_to(root):
        raise ValueError("private dataset required")
    return folder


def load(config):
    folder = location(config)
    atlas = json.loads((folder / "atlas-private-import-v1.json").read_text(encoding="utf-8-sig"))
    # Only expose the already-used training snapshot. Never send held-out rows to the editor.
    train = {
        r["id"]: r
        for r in map(
            json.loads,
            (Path(config["snapshot"]) / "train.jsonl").read_text(encoding="utf-8-sig").splitlines(),
        )
    }
    assignments = [
        json.loads(line)
        for line in Path(config["assignments"]).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    groups = {r["group_id"] for r in assignments if r["split"] != "train"}
    rows = []
    for row in atlas["lexicon"]:
        pair = train.get(row["id"])
        if pair and pair.get("split") == "train" and pair.get("group_id") not in groups:
            rows.append({**row, "split": "train"})
    return atlas, rows


def view(config):
    with LOCK:
        atlas, rows = load(config)
        ids = {r["id"] for r in rows}
        entries = {k: v for k, v in atlas["entries"].items() if k in ids}
        for entry in entries.values():
            if entry.get("review_basis") == "owner_directed_bulk_status":
                entry["tags"] = sorted(set(entry.get("tags", [])) | {"auto_labeled"})
        return {
            "version": atlas["version"],
            "lexicon": rows,
            "entries": entries,
            "history": [],
            "private": True,
        }


def save(config, changes):
    if not isinstance(changes, list) or not 1 <= len(changes) <= 1000:
        raise ValueError("invalid changes")
    with LOCK:
        folder = location(config)
        atlas, rows = load(config)
        allowed = {r["id"] for r in rows}
        updated = copy.deepcopy(atlas)
        now = datetime.now(UTC).isoformat()
        seen, log = set(), []
        for change in changes:
            ident = change["id"]
            old = updated["entries"].get(ident)
            if ident not in allowed or ident in seen or not old:
                raise ValueError("unknown entry")
            if change.get("revision") != old.get("revision", 0):
                raise ValueError("revision conflict")
            tags, text, status = change.get("tags"), change.get("translation"), change.get("status")
            if (
                not isinstance(tags, list)
                or not all(isinstance(t, str) and t in TAGS for t in tags)
                or not isinstance(text, str)
                or len(text) > 500
                or status not in ("pending", "reviewed")
            ):
                raise ValueError("invalid label")
            seen.add(ident)
            new = {
                **old,
                "tags": sorted(set(tags)),
                "translation": text,
                "status": status,
                "revision": old.get("revision", 0) + 1,
                "updated_at": now,
                "review_basis": "local_annotation",
            }
            updated["entries"][ident] = new
            log.append({"id": ident, "revision": new["revision"]})
        updated["version"] += 1
        updated.setdefault("history", []).append(
            {
                "version": updated["version"],
                "updated_at": now,
                "action": "local_annotation",
                "changes": log,
            }
        )
        versions = folder / "atlas-versions"
        versions.mkdir(exist_ok=True)
        archive = versions / ("v" + str(updated["version"]) + ".json")
        if archive.exists():
            raise ValueError("version already exists")
        atomic(archive, updated)
        atomic(folder / "atlas-private-import-v1.json", updated)
        return {
            "version": updated["version"],
            "updated_at": now,
            "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        }


def words(text):
    text = re.sub(r"\[[^\]]*\]", " ", text or "").replace("|", " ")
    return len(re.findall(r"[^\W\d_]+(?:[’'-][^\W\d_]+)*", text, re.UNICODE))


def profile(config):
    folder = location(config)
    villages = {}
    with (folder / "utterances_moma.jsonl").open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            place = row.get("settlement") or "Unknown"
            villages.setdefault(place, []).append(words(row.get("readable") or row.get("raw")))
    atlas, rows = load(config)
    entries = list(atlas["entries"].values())
    all_words = [n for values in villages.values() for n in values]
    return {
        "scope": "Normalized local MoMa utterance layer",
        "verified": datetime.now(UTC).date().isoformat(),
        "utterances": len(all_words),
        "words": sum(all_words),
        "median_words": median(all_words) if all_words else 0,
        "settlements": [
            {"name": name, "utterances": len(values), "words": sum(values)}
            for name, values in sorted(villages.items())
        ],
        "annotation": {
            "total": len(entries),
            "training_queue": len(rows),
            "reviewed": sum(e.get("status") == "reviewed" for e in entries),
            "last_revised": max((e.get("updated_at") or "" for e in entries), default=""),
            "tags": {
                tag: sum(
                    tag in e.get("tags", [])
                    or (
                        tag == "auto_labeled"
                        and e.get("review_basis") == "owner_directed_bulk_status"
                    )
                    for e in entries
                )
                for tag in sorted(TAGS)
            },
        },
        "word_method": "Unicode word tokens after removing bracketed editorial additions and pipes",
    }
