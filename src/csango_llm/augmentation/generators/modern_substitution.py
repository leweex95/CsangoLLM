"""Bounded local modern substitution using reviewed templates and concept compatibility."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.augmentation.quality.screen import _rights
from csango_llm.augmentation.templates import digest
from csango_llm.data.splits.partition import check_descendants

Row = Mapping[str, Any]
PROFILE = ("pos", "inflection", "number", "domain", "restriction")
VERSION = "d04-reviewed-substitution-v1"


def _matches(template: str, original: str) -> bool:
    if template.count("{slot}") != 1:
        return False
    before, after = template.split("{slot}")
    if not original.startswith(before) or not original.endswith(after):
        return False
    end = len(original) - len(after) if after else len(original)
    token = original[len(before):end]
    return bool(token) and all(c.isalpha() or c in "'-" for c in token)


def generate(templates: Sequence[Row], parents: Mapping[str, Row], concepts: Mapping[str, Row],
             plans: Sequence[Row], *, assignments: Sequence[Row],
             ancestry: Mapping[str, Sequence[str]], registry: Mapping[str, Row],
             limit: int = 100, per_concept: int = 5, per_template: int = 5
             ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Apply explicitly reviewed compatibility plans. All outputs remain synthetic."""
    if not 1 <= limit <= 5000 or min(per_concept, per_template) < 1:
        raise ValueError("invalid generation bounds")
    index = {t["id"]: t for t in templates}
    if len(index) != len(templates) or len({a["id"] for a in assignments}) != len(assignments):
        raise ValueError("duplicate template or assignment")
    amap = {a["id"]: a for a in assignments}
    rows: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    rejected: Counter[str] = Counter()
    cc: Counter[str] = Counter()
    tc: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    for plan in sorted(plans, key=digest):
        if len(rows) >= limit:
            break
        tid, cid = plan.get("template_id"), plan.get("concept_id")
        if not isinstance(tid, str) or not isinstance(cid, str):
            rejected["missing_input"] += 1
            continue
        t = index.get(tid)
        c = concepts.get(cid)
        if not t or not c or len(t.get("parent_ids", [])) != 1:
            rejected["missing_input"] += 1
            continue
        pid = t["parent_ids"][0]
        p = parents.get(pid)
        if (not p or check("sentence_pair", dict(p)) or p["split"] != "train"
                or p["quality_status"] != "accepted" or p["target_origin"] != "attested"
                or t.get("split") != "train" or pid not in amap
                or t.get("group_id") != amap[pid]["group_id"]
                or t.get("source_id") != p["source_id"] or t.get("rights_ref") != p["rights_ref"]
                or not _rights(p, registry) or check_descendants(ancestry, assignments, [pid])):
            rejected["unsafe_parent"] += 1
            continue
        if (check("modern_lexicon", dict(c)) or c["concept_id"] != cid
                or c["quality_status"] != "accepted" or c["status"] not in ("attested", "proposed")
                or not _rights(c, registry) or not c["evidence_ids"]
                or check_descendants(ancestry, assignments, c["evidence_ids"])):
            rejected["unsafe_concept"] += 1
            continue
        profile = t.get("slot", {})
        reviewed = plan.get("compatibility", {})
        if (reviewed.get("status") != "accepted" or not reviewed.get("review_ref")
                or reviewed.get("template_sha256") != digest(dict(t))
                or reviewed.get("concept_sha256") != digest(dict(c))
                or any(not profile.get(k) or reviewed.get(k) != profile[k] for k in PROFILE)):
            rejected["compatibility"] += 1
            continue
        i = plan.get("form_index")
        if type(i) is not int or not 0 <= i < len(c["forms"]):
            rejected["form"] += 1
            continue
        form = c["forms"][i]
        hu, cs = t["hu"], t["cs_text"]
        if not _matches(hu, p["hu"]) or not _matches(cs, p["cs_text"]):
            rejected["template"] += 1
            continue
        hu, cs = hu.replace("{slot}", form["hu"]), cs.replace("{slot}", form["cs"])
        key = (" ".join(hu.casefold().split()), " ".join(cs.casefold().split()))
        if key in seen or key == (" ".join(p["hu"].casefold().split()),
                                  " ".join(p["cs_text"].casefold().split())):
            rejected["duplicate"] += 1
            continue
        if cc[cid] >= per_concept or tc[tid] >= per_template:
            rejected["quota"] += 1
            continue
        ident = digest([VERSION, tid, cid, i, hu, cs])
        row = {k: p[k] for k in ("source_id", "source_locator", "rights_ref", "language",
                                "dialect", "settlement", "document_group", "speaker_group",
                                "normalization_version")}
        row.update({"id": ident, "schema_version": "1.0.0",
                    "lineage": sorted({pid, tid, *c["evidence_ids"]}),
                    "provenance_type": "synthetic", "quality_status": "unreviewed",
                    "hu": hu, "cs_raw": cs, "cs_text": cs, "target_origin": "synthetic",
                    "source_origin": "synthetic", "split": "train", "confidence": "unknown",
                    "generation_method": VERSION, "generator_version": VERSION,
                    "parent_ids": [pid], "modern_concept_ids": [cid]})
        if check("synthetic_pair", row):
            rejected["schema"] += 1
            continue
        seen.add(key)
        cc[cid] += 1
        tc[tid] += 1
        rows.append(row)
        evidence.append({"id": ident, "template_id": tid, "parent_id": pid, "concept_id": cid,
                         "concept_status": c["status"], "form_index": i,
                         "concept_source_id": c["source_id"],
                         "concept_source_locator": c["source_locator"],
                         "concept_rights_ref": c["rights_ref"],
                         "concept_evidence_ids": list(c["evidence_ids"]),
                         "compatibility_ref": reviewed["review_ref"], "generation_version": VERSION,
                         "sentence_confidence": "unknown", "term_status": c["status"]})
    return rows, evidence, {"count": len(rows), "by_concept": dict(cc), "by_template": dict(tc),
                            "rejected": dict(rejected), "sha256": digest(rows)}


def write_bundle(output: Path, rows: Sequence[Row], evidence: Sequence[Row], report: Row) -> None:
    """Write a new local research bundle supplied by the caller."""
    if report["sha256"] != digest(rows):
        raise ValueError("candidate digest differs")
    output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, items in (("synthetic_modern_substitution_candidates.jsonl", rows),
                        ("provenance.jsonl", evidence)):
        data = b"".join((json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n").encode()
                        for x in items)
        (output / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    (output / "coverage.json").write_text(json.dumps(dict(report) | {"files": hashes}, indent=2),
                                         encoding="utf-8")
