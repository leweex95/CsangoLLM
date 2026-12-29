"""Conservative, local synthetic-pair screening. Acceptance is not linguistic validation."""

from __future__ import annotations

import argparse
import json
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.data.splits.partition import check_descendants

Row = Mapping[str, Any]
CollisionCheck = Callable[[str], Sequence[str]]


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def tokens(text: str) -> set[str]:
    import re

    return set(re.findall(r"[^\W\d_]+", normalize(text)))


@dataclass(frozen=True)
class QualityConfig:
    min_ratio: float = 0.4
    max_ratio: float = 2.5
    near_threshold: float = 0.9
    max_parent: int = 20
    max_concept: int = 20
    max_template: int = 20

    def __post_init__(self) -> None:
        if not 0 < self.min_ratio <= self.max_ratio or not 0 < self.near_threshold <= 1:
            raise ValueError("invalid length or similarity thresholds")
        if min(self.max_parent, self.max_concept, self.max_template) < 1:
            raise ValueError("balance caps must be positive")


def _rights(row: Row, registry: Mapping[str, Row]) -> bool:
    receipt = registry.get(row["rights_ref"])
    if not receipt or receipt.get("id") != row["rights_ref"]:
        return False
    if receipt.get("source_locator") != row["source_id"]:
        return False
    if check("source_registry", dict(receipt)):
        return False
    return all(
        receipt["rights"][action]["value"] == "allowed"
        and receipt["rights"][action]["evidence"]
        and receipt["rights"][action]["evidence_date"]
        for action in ("store", "train")
    )


def screen(
    rows: Sequence[Row],
    *,
    assignments: Sequence[Row],
    ancestry: Mapping[str, Sequence[str]],
    registry: Mapping[str, Row],
    concepts: Mapping[str, Row],
    collision_check: CollisionCheck | None = None,
    domains: Mapping[str, str] | None = None,
    templates: Mapping[str, str] | None = None,
    lexicon: Sequence[Row] = (),
    romanian_terms: Sequence[str] = (),
    config: QualityConfig | None = None,
) -> dict[str, Any]:
    """Screen in input order. Collision checker returns reason codes only, never held-out text.

    An absent steward check makes every otherwise eligible row require review.
    Registry and concept records must be independently verified by the caller.
    """
    cfg = config or QualityConfig()
    decisions: list[dict[str, Any]] = []
    accepted: list[tuple[str, str]] = []
    postings: dict[str, set[int]] = {}
    exact_hu: set[str] = set()
    exact_cs: set[str] = set()
    domain_counts: Counter[str] = Counter()
    seen_ids: set[str] = set()
    parent_counts: Counter[str] = Counter()
    concept_counts: Counter[str] = Counter()
    template_counts: Counter[str] = Counter()
    for row in rows:
        ident = str(row.get("id", ""))
        reject: set[str] = set()
        review: set[str] = set()
        if ident in seen_ids:
            reject.add("duplicate_id")
        if check("synthetic_pair", dict(row)):
            reject.add("schema")
        else:
            if row["provenance_type"] != "synthetic" or row["target_origin"] != "synthetic":
                reject.add("not_synthetic")
            if row["split"] != "train":
                reject.add("not_train")
            if row["quality_status"] == "rejected":
                reject.add("previously_rejected")
            if not row["parent_ids"] or not row["lineage"]:
                reject.add("missing_lineage")
            if not _rights(row, registry):
                reject.add("rights_unverified")
            if check_descendants(ancestry, assignments, row["parent_ids"]):
                reject.add("unsafe_ancestry")
            if not all(row[k].strip() for k in ("hu", "cs_raw", "cs_text")):
                reject.add("empty_text")
            hu, cs = normalize(row["hu"]), normalize(row["cs_text"])
            ht, ct = tokens(hu), tokens(cs)
            ratio = len(cs.split()) / max(1, len(hu.split()))
            if not cfg.min_ratio <= ratio <= cfg.max_ratio:
                review.add("length_ratio")
            if hu == cs:
                review.add("source_target_identical")
            if not ht or not ct:
                review.add("no_word_tokens")
            if row["confidence"] in ("low", "unknown") or row["quality_status"] == "uncertain":
                review.add("uncertain")
            if collision_check is None:
                review.add("steward_check_missing")
            elif collision_check(ident):
                reject.add("held_out_collision")
            supported: set[str] = set()
            for entry in lexicon:
                if (check("attested_lexicon", dict(entry))
                        or entry["quality_status"] != "accepted"
                        or entry["provenance_type"] != "attested"
                        or not _rights(entry, registry)):
                    continue
                if check_descendants(ancestry, assignments, entry["evidence_ids"]):
                    continue
                for form in entry["forms"]:
                    if tokens(form["hu"]) and tokens(form["hu"]) <= ht:
                        supported.update(tokens(form["cs"]))
            for cid in row["modern_concept_ids"]:
                concept = concepts.get(cid)
                if (not concept or check("modern_lexicon", dict(concept))
                        or concept["concept_id"] != cid
                        or concept["quality_status"] != "accepted"
                        or not _rights(concept, registry)
                        or concept["status"] not in ("attested", "proposed")):
                    reject.add("concept_unapproved")
                else:
                    for form in concept["forms"]:
                        if tokens(form["hu"]) <= ht:
                            supported.update(tokens(form["cs"]))
                            if not tokens(form["cs"]) <= ct:
                                review.add("concept_target_missing")
                    if concept["status"] == "proposed":
                        review.add("proposed_vocabulary")
            if not supported:
                review.add("alignment_evidence_missing")
            # Lexical support is partial evidence only, never a semantic judgment.
            if supported and not supported <= ct:
                review.add("unsupported_target_span")
            ro = set().union(*(tokens(term) for term in romanian_terms))
            if ct and len(ct & ro) / len(ct) > 0.5:
                review.add("romanian_overlap")
            if not reject:
                grams = {f"{side}:{s[i:i+3]}" for side, s in (("h", hu), ("c", cs))
                         for i in range(len(s) - 2)}
                if hu in exact_hu or cs in exact_cs:
                    reject.add("duplicate")
                candidates = set().union(*(postings.get(g, set()) for g in grams))
                if cfg.near_threshold < 0.8:
                    candidates = set(range(len(accepted)))
                for index in sorted(candidates):
                    old_hu, old_cs = accepted[index]
                    if min(len(hu), len(old_hu)) >= 8 and (
                        SequenceMatcher(None, hu, old_hu, autojunk=False).ratio()
                        >= cfg.near_threshold
                        or SequenceMatcher(None, cs, old_cs, autojunk=False).ratio()
                        >= cfg.near_threshold
                    ):
                        review.add("near_duplicate")
                        break
                for parent in row["parent_ids"]:
                    if parent_counts[parent] >= cfg.max_parent:
                        review.add("parent_cap")
                for cid in row["modern_concept_ids"]:
                    if concept_counts[cid] >= cfg.max_concept:
                        review.add("concept_cap")
                template = (templates or {}).get(ident) or str(row["generation_method"])
                if template_counts[template] >= cfg.max_template:
                    review.add("template_cap")
                if not review and not reject:
                    for gram in grams:
                        postings.setdefault(gram, set()).add(len(accepted))
                    exact_hu.add(hu)
                    exact_cs.add(cs)
                    accepted.append((hu, cs))
                    domain_counts.update((domains or {}).get(cid, "unknown")
                                         for cid in row["modern_concept_ids"])
                    parent_counts.update(row["parent_ids"])
                    concept_counts.update(row["modern_concept_ids"])
                    template_counts[template] += 1
        if ident in seen_ids:
            reject.add("duplicate_id")
        seen_ids.add(ident)
        status = "reject" if reject else "review" if review else "accept"
        decisions.append({"id": ident, "status": status, "reasons": sorted(reject | review)})
    counts = Counter(d["status"] for d in decisions)
    return {
        "decisions": decisions,
        "counts": {k: counts[k] for k in ("accept", "review", "reject")},
        "acceptance_rate": counts["accept"] / len(rows) if rows else 0.0,
        "accepted_domain_counts": dict(sorted(domain_counts.items())),
        "accepted_parent_counts": dict(sorted(parent_counts.items())),
        "accepted_concept_counts": dict(sorted(concept_counts.items())),
        "accepted_template_counts": dict(sorted(template_counts.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Screen synthetic JSONL using local evidence")
    parser.add_argument("rows", type=Path)
    parser.add_argument("context", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    context = json.loads(args.context.read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in args.rows.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    collisions = context.get("collision_reasons")
    checker = None if collisions is None else lambda ident: collisions.get(ident, ["unchecked"])
    result = screen(rows, assignments=context["assignments"], ancestry=context["ancestry"],
                    registry=context["registry"], concepts=context["concepts"],
                    collision_check=checker, domains=context.get("domains"),
                    templates=context.get("templates"), lexicon=context.get("lexicon", []),
                    romanian_terms=context.get("romanian_terms", []),
                    config=QualityConfig(**context.get("config", {})))
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
