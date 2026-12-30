"""Extract bounded paired templates from explicitly reviewed training alignments."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.augmentation.quality.screen import _rights
from csango_llm.data.splits.partition import check_descendants

Row = Mapping[str, Any]
SLOT_FIELDS = ("pos", "sense", "inflection", "number", "domain", "restriction", "review_ref")


def digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def _slot(text: str, span: Any) -> str:
    if (not isinstance(span, list) or len(span) != 2 or any(type(n) is not int for n in span)
            or not 0 <= span[0] < span[1] <= len(text)):
        raise ValueError("invalid span")
    a, b = span

    def word(c: str) -> bool:
        return bool(re.match(r"\w", c))

    if (not all(word(c) for c in text[a:b])
            or (a and word(text[a - 1])) or (b < len(text) and word(text[b]))):
        raise ValueError("span must cover one complete token")
    return text[:a] + "{slot}" + text[b:]


def extract(parents: Sequence[Row], annotations: Mapping[str, Sequence[Row]], *,
            assignments: Sequence[Row], ancestry: Mapping[str, Sequence[str]],
            registry: Mapping[str, Row], limit: int = 100, per_group: int = 5
            ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Use one explicitly aligned token per template. Never infer lexical equivalence."""
    if not 1 <= limit <= 10000 or per_group < 1:
        raise ValueError("invalid bounds")
    amap = {a["id"]: a for a in assignments}
    if len(amap) != len(assignments) or len({p["id"] for p in parents}) != len(parents):
        raise ValueError("duplicate IDs")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    rejected: Counter[str] = Counter()
    for p in parents:
        if (check("sentence_pair", dict(p)) or p.get("split") != "train"
                or p.get("quality_status") != "accepted" or p.get("target_origin") != "attested"):
            raise ValueError("invalid training parent")
        if not _rights(p, registry) or check_descendants(ancestry, assignments, [p["id"]]):
            raise PermissionError("rights or train ancestry unverified")
        if (p["id"] not in amap or amap[p["id"]]["split"] != "train"
                or amap[p["id"]].get("source_id") != p["source_id"]):
            raise PermissionError("parent assignment missing")
        group = amap[p["id"]]["group_id"]
        slots = annotations.get(p["id"], ())
        if not slots:
            rejected["no_reviewed_alignment"] += 1
        for slot in slots:
            if (slot.get("status") != "accepted" or slot.get("parent_sha256") != digest(dict(p))
                    or slot.get("role") != "respondent" or slot.get("complete") is not True
                    or any(not isinstance(slot.get(k), str) or not slot[k].strip()
                           for k in SLOT_FIELDS)):
                rejected["unreviewed_alignment"] += 1
                continue
            try:
                hu = _slot(p["hu"], slot.get("hu_span"))
                cs = _slot(p["cs_text"], slot.get("cs_span"))
            except ValueError:
                rejected["invalid_span"] += 1
                continue
            body = {"hu": hu, "cs_text": cs, "slot": {k: slot[k] for k in SLOT_FIELDS},
                    "parent_ids": [p["id"]], "group_id": group, "split": "train",
                    "source_id": p["source_id"], "rights_ref": p["rights_ref"],
                    "source_origin": p["source_origin"], "target_origin": p["target_origin"],
                    "provenance_type": "derived_template"}
            body["id"] = "tpl-" + digest(body)
            groups[group].append(body)
    # Round-robin groups, with deterministic within-group ordering and deduplication.
    result = []
    seen = set()
    for group in groups:
        groups[group].sort(key=lambda t: t["id"])
    for _ in range(per_group):
        for group in sorted(groups):
            while groups[group]:
                candidate = groups[group].pop(0)
                key = (candidate["hu"].casefold(), candidate["cs_text"].casefold())
                if key in seen:
                    rejected["duplicate_template"] += 1
                    continue
                seen.add(key)
                result.append(candidate)
                break
            if len(result) >= limit:
                break
        if len(result) >= limit:
            break
        if not any(groups.values()):
            break
    report = {"count": len(result), "by_slot": dict(Counter(t["slot"]["pos"] for t in result)),
              "by_domain": dict(Counter(t["slot"]["domain"] for t in result)),
              "by_group": dict(Counter(t["group_id"] for t in result)),
              "rejected": dict(rejected), "sha256": digest(result)}
    return result, report


def write_bundle(output: Path, templates: Sequence[Row], report: Row) -> None:
    """Write a new private research directory supplied by the caller."""
    if report["sha256"] != digest(templates):
        raise ValueError("template digest differs")
    output.mkdir(parents=True, exist_ok=False)
    data = b"".join(json.dumps(t, ensure_ascii=False, sort_keys=True).encode() + b"\n"
                    for t in templates)
    (output / "sentence_templates.jsonl").write_bytes(data)
    manifest = {"schema_version": "1.0.0", "kind": "private_research",
                "file_sha256": hashlib.sha256(data).hexdigest(), "count": len(templates)}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (output / "coverage.json").write_text(json.dumps(dict(report), indent=2), encoding="utf-8")
}
