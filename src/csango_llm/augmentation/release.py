"""Build a local balanced synthetic release using D06 and a pinned steward report."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.augmentation.quality.screen import QualityConfig, _rights, normalize, screen
from csango_llm.augmentation.templates import digest
from csango_llm.data.splits.partition import check_descendants

Row = Mapping[str, Any]


def build(authentic: Sequence[Row], streams: Mapping[str, Sequence[Row]], *,
          assignments: Sequence[Row], ancestry: Mapping[str, Sequence[str]],
          registry: Mapping[str, Row], concepts: Mapping[str, Row], steward: Row,
          steward_sha256: str, domains: Mapping[str, str], templates: Mapping[str, str],
          lexicon: Sequence[Row] = (), seed: int = 42, limit: int = 10000,
          per_group: int = 20, per_concept: int = 20, per_template: int = 20,
          inspection: Row | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Retain every eligible source row and select screened candidates without opening test data."""
    if not 1 <= limit <= 15000 or min(per_group, per_concept, per_template) < 1:
        raise ValueError("invalid release bounds")
    if not authentic or len({r["id"] for r in authentic}) != len(authentic):
        raise ValueError("nonempty unique training parents required")
    if len({a["id"] for a in assignments}) != len(assignments):
        raise ValueError("duplicate assignment")
    amap = {a["id"]: a for a in assignments}
    for r in authentic:
        if (check("sentence_pair", dict(r)) or r["split"] != "train"
                or r["quality_status"] != "accepted" or r["target_origin"] != "attested"
                or not _rights(r, registry) or check_descendants(ancestry, assignments, [r["id"]])):
            raise PermissionError("unsafe training parent")
    candidates = [dict(r) for name in sorted(streams) for r in streams[name]]
    if len({r["id"] for r in candidates}) != len(candidates):
        raise ValueError("duplicate candidate ID across streams")
    stream_by_id = {r["id"]: name for name, items in streams.items() for r in items}
    if (digest(dict(steward)) != steward_sha256 or not steward.get("steward_ref")
            or steward.get("candidates_sha256") != digest(candidates)):
        raise ValueError("steward report does not bind candidate inputs")
    results = steward.get("results")
    if not isinstance(results, dict) or set(results) != {r["id"] for r in candidates}:
        raise ValueError("complete steward results required")
    if any(v not in ("clear", "collision", "unchecked") for v in results.values()):
        raise ValueError("invalid steward result")
    # D06 sees only collision codes. Unknown results cannot be accepted.
    ordered = sorted(candidates, key=lambda r: digest([seed, r["id"]]))
    d06 = screen(ordered, assignments=assignments, ancestry=ancestry, registry=registry,
                 concepts=concepts, lexicon=lexicon, domains=domains, templates=templates,
                 collision_check=lambda ident: [] if results[ident] == "clear" else ["blocked"],
                 config=QualityConfig(max_parent=per_group, max_concept=per_concept,
                                      max_template=per_template))
    decision = {d["id"]: d for d in d06["decisions"]}
    rejected: Counter[str] = Counter()
    pools: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    hu_seen = {normalize(r["hu"]) for r in authentic}
    cs_seen = {normalize(r["cs_text"]) for r in authentic}
    for row in ordered:
        d = decision[row["id"]]
        if d["status"] != "accept":
            rejected.update(d["reasons"] or [d["status"]])
            continue
        if not row.get("parent_ids") or any(p not in amap for p in row["parent_ids"]):
            rejected["missing_direct_group"] += 1
            continue
        domain = (domains.get(row["modern_concept_ids"][0], "unknown")
                  if row["modern_concept_ids"] else "unknown")
        pools[(domain, stream_by_id[row["id"]])].append(row)
    selected: list[dict[str, Any]] = []
    groups: Counter[str] = Counter()
    concepts_used: Counter[str] = Counter()
    templates_used: Counter[str] = Counter()
    while pools and len(selected) < limit:
        for key in sorted(list(pools)):
            row = pools[key].pop(0)
            if not pools[key]:
                del pools[key]
            hu, cs = normalize(row["hu"]), normalize(row["cs_text"])
            gids = {amap[p]["group_id"] for p in row["parent_ids"]}
            cids = row["modern_concept_ids"]
            template = templates.get(row["id"]) or row["generation_method"]
            if hu in hu_seen or cs in cs_seen:
                rejected["duplicate_train_or_selected"] += 1
            elif (any(groups[g] >= per_group for g in gids)
                  or any(concepts_used[c] >= per_concept for c in cids)
                  or templates_used[template] >= per_template):
                rejected["balance_cap"] += 1
            else:
                selected.append(row)
                hu_seen.add(hu)
                cs_seen.add(cs)
                groups.update(gids)
                concepts_used.update(cids)
                templates_used[template] += 1
            if len(selected) >= limit:
                break
    ids = {r["id"] for r in selected}
    reviewed = (inspection or {}).get("ids", [])
    if (not isinstance(reviewed, list) or len(set(reviewed)) != len(reviewed)
            or not set(reviewed) <= ids or (reviewed and not (inspection or {}).get("review_ref"))):
        raise ValueError("invalid inspection receipt")
    method_counts = Counter(stream_by_id[r["id"]] for r in selected)
    def token_count(items: Sequence[Row]) -> int:
        return sum(len(r["hu"].split()) + len(r["cs_text"].split()) for r in items)

    report = {
        "kind": "local_research", "seed": seed, "limit": limit,
        "caps": {"group": per_group, "concept": per_concept, "template": per_template},
        "source_count": len(authentic),
        "authentic_count": sum(r["source_origin"] == "attested" for r in authentic),
        "weak_source_count": sum(r["source_origin"] != "attested" for r in authentic),
        "synthetic_count": len(selected),
        "source_origins": dict(Counter(r["source_origin"] for r in authentic)),
        "source_tokens": token_count(authentic), "synthetic_tokens": token_count(selected),
        "by_stream": dict(method_counts), "by_group": dict(groups),
        "by_concept": dict(concepts_used), "by_template": dict(templates_used),
        "by_domain": dict(Counter((domains.get(r["modern_concept_ids"][0], "unknown")
                                  if r["modern_concept_ids"] else "unknown") for r in selected)),
        "by_confidence": dict(Counter(r["confidence"] for r in selected)),
        "rejected": dict(rejected), "d06_counts": d06["counts"],
        "inspection_count": len(reviewed), "inspection_ref": (inspection or {}).get("review_ref"),
        "retrieval_ablation": "inconclusive",
        "authentic_sha256": digest(authentic), "synthetic_sha256": digest(selected),
        "steward_sha256": steward_sha256, "streams_sha256": digest(dict(streams)),
        "mix": {"authentic_ids": [r["id"] for r in authentic],
                "synthetic_ids": [r["id"] for r in selected],
                "policy": "retain all source rows; sample synthetic with replacement disabled"},
    }
    return selected, report


def write_bundle(output: Path, synthetic: Sequence[Row], report: Row) -> None:
    if digest(synthetic) != report["synthetic_sha256"]:
        raise ValueError("synthetic checksum differs")
    output.mkdir(parents=True, exist_ok=False)
    data = b"".join((json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n").encode()
                    for r in synthetic)
    (output / "synthetic_train.jsonl").write_bytes(data)
    manifest = dict(report) | {"synthetic_file_sha256": hashlib.sha256(data).hexdigest()}
    (output / "augmentation_report.json").write_text(json.dumps(manifest, indent=2),
                                                      encoding="utf-8")
