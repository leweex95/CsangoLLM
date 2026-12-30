"""Bounded hypothetical modern-domain pairs from reviewed frames and C08 proposals."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.augmentation.framework import Config
from csango_llm.augmentation.quality.screen import _rights, tokens
from csango_llm.augmentation.templates import digest
from csango_llm.data.splits.partition import check_descendants
from csango_llm.linguistics.modern.concepts import validate as validate_concepts

Row = Mapping[str, Any]
DOMAINS = {"computing", "internet_ai", "healthcare", "education", "employment",
           "public_services", "transport", "household_urban"}
STOP = {"a", "az", "és", "egy", "hogy", "nem", "is", "van", "ez", "ő", "mi"}
VERSION = "d05-modern-domain-v1"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lines(data: bytes) -> list[dict]:
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def _index(rows: Sequence[Row], key: str) -> dict[str, Row]:
    result = {}
    for row in rows:
        ident = row.get(key)
        if not isinstance(ident, str) or not ident or ident in result:
            raise ValueError("missing or duplicate identifier")
        result[ident] = row
    return result


@dataclass(frozen=True)
class C08:
    rows: Mapping[str, Row]
    metadata: Mapping[str, Row]
    provenance: Mapping[str, Row]
    manifest_sha256: str


def load_c08(*, manifest: bytes, manifest_sha256: str, lexicon: bytes,
             provenance: bytes, concepts: bytes) -> C08:
    """Verify C08 and C04 bytes. This does not grant training rights."""
    if sha(manifest) != manifest_sha256:
        raise ValueError("C08 manifest checksum differs")
    m = json.loads(manifest)
    if (m.get("status") != "partial" or m["sha256"]["modern_lexicon.jsonl"] != sha(lexicon)
            or m["sha256"]["modern_lexicon_provenance.jsonl"] != sha(provenance)
            or m["input_sha256"]["concepts"] != sha(concepts)):
        raise ValueError("C08 input checksum differs")
    metadata = lines(concepts)
    validate_concepts(metadata)
    rows = _index(lines(lexicon), "concept_id")
    prov = _index(lines(provenance), "concept_id")
    if set(rows) != set(prov) or set(rows) - set(_index(metadata, "id")):
        raise ValueError("C08 concept join differs")
    return C08(rows, _index(metadata, "id"), prov, manifest_sha256)


def _screened(bundle: C08, clearances: Mapping[str, Row], registry: Mapping[str, Row],
              assignments: Sequence[Row], ancestry: Mapping[str, Sequence[str]]
              ) -> dict[str, Row]:
    amap = _index(assignments, "id")
    eligible = {}
    for cid, row in bundle.rows.items():
        side, meta = bundle.provenance[cid], bundle.metadata[cid]
        clearance = clearances.get(cid, {})
        review = side.get("gate_review", {})
        if (check("modern_lexicon", dict(row)) or row["status"] != "proposed"
                or row["provenance_type"] != "proposed" or len(row["forms"]) != 1
                or side.get("screening") not in {"human_reviewed", "automatically_screened"}
                or side.get("selected_origin") not in {
                    "descriptive_paraphrase", "romanian_borrowing"}
                or review.get("decision") != "plausible" or review.get("synthetic_use") != "allowed"
                or review.get("semantic_check") != "aligned"
                or review.get("spelling_check") != "checked"
                or review.get("form") != row["forms"][0]["cs"]
                or not review.get("rights_reference") or not review.get("review_reference")
                or row["lemma"] != meta["lemma"] or row["gloss"] != meta["sense"]
                or row["forms"][0]["hu"] != meta["lemma"]):
            continue
        if (clearance.get("status") != "approved_for_synthetic_generation"
                or clearance.get("digest") != digest([row, side])
                or clearance.get("rights_ref") != row["rights_ref"]
                or not clearance.get("overlap_review_ref")
                or not _rights(row, registry)):
            continue
        # Independent reference IDs are permitted only with the explicit overlap
        # clearance above. Known corpus ancestry must be train-only.
        known = [i for i in row["evidence_ids"] if i in amap or i in ancestry]
        if known and check_descendants(ancestry, assignments, known):
            continue
        if meta["domain"] not in DOMAINS:
            continue
        eligible[cid] = row
    return eligible


def screened_for_d06(bundle: C08, clearances: Mapping[str, Row], registry: Mapping[str, Row],
                     assignments: Sequence[Row], ancestry: Mapping[str, Sequence[str]]
                     ) -> dict[str, Row]:
    """Return a synthetic-use-only view. Proposed status and original C08 stay intact."""
    return {cid: dict(row) | {"quality_status": "accepted"}
            for cid, row in _screened(bundle, clearances, registry, assignments, ancestry).items()}


def _frame_valid(frame: Row) -> bool:
    fields = ("id", "domain", "pos", "case", "number", "act", "tense", "polarity",
              "hu", "cs", "review_ref", "semantic_class")
    if (any(not isinstance(frame.get(k), str) or not frame[k].strip() for k in fields)
            or frame.get("status") != "accepted" or frame["domain"] not in DOMAINS):
        return False
    if (frame["act"] not in {"statement", "question", "command", "dialogue"}
            or frame["tense"] not in {"present", "past", "future", "other"}
            or frame["polarity"] not in {"positive", "negative"}):
        return False
    return all(frame[k].count("{term}") == 1
               and "{" not in frame[k].replace("{term}", "")
               and "}" not in frame[k].replace("{term}", "") for k in ("hu", "cs"))


def run_pilot(
    *, bundle: C08, clearances: Mapping[str, Row], realizations: Mapping[str, Sequence[Row]],
    frames: Sequence[Row], parents: Sequence[Row], assignments: Sequence[Row],
    ancestry: Mapping[str, Sequence[str]], registry: Mapping[str, Row], work: Path,
    config: Config | None = None, max_per_concept: int = 5, max_per_frame: int = 20,
    fixture: bool = False,
) -> dict[str, Any]:
    """Generate a bounded pilot. Frames and exact term realizations are reviewed inputs.

    No inflection is inferred. C08 screening alone does not grant rights. A separate
    source clearance is required. The caller must keep all outputs private.
    """
    cfg = config or Config()
    if cfg.target > 300 or cfg.max_attempts > 3000 or min(max_per_concept, max_per_frame) < 1:
        raise ValueError("pilot bounds exceeded")
    if (not parents or not frames or len(frames) > 100
            or any(not _frame_valid(f) for f in frames)):
        raise ValueError("train parents and reviewed frames required")
    _index(frames, "id")
    amap = _index(assignments, "id")
    _index(parents, "id")
    for p in parents:
        if (check("sentence_pair", dict(p)) or p.get("split") != "train"
                or p.get("target_origin") != "attested" or p.get("quality_status") != "accepted"
                or not _rights(p, registry) or check_descendants(ancestry, assignments, [p["id"]])):
            raise PermissionError("unverified train parent")
        if p["id"] not in amap or amap[p["id"]]["split"] != "train":
            raise PermissionError("missing train assignment")
    eligible = _screened(bundle, clearances, registry, assignments, ancestry)
    options = []
    for cid, row in sorted(eligible.items()):
        meta = bundle.metadata[cid]
        for form in realizations.get(cid, ()):
            if (form.get("status") != "accepted" or not form.get("review_ref")
                    or form.get("concept_sha256") != digest(dict(row))
                    or form.get("base_form") != row["forms"][0]
                    or form.get("origin") != "proposed"
                    or any(not isinstance(form.get(k), str) or not form[k].strip()
                           for k in ("hu", "cs", "pos", "case", "number", "semantic_class"))):
                continue
            for frame in frames:
                if (frame["domain"] != meta["domain"] or frame["pos"] != meta["pos"]
                        or any(frame[k] != form[k] for k in
                               ("pos", "case", "number", "semantic_class"))):
                    continue
                hu = frame["hu"].replace("{term}", form["hu"])
                cs = frame["cs"].replace("{term}", form["cs"])
                order = digest([cfg.seed, cid, frame["id"], form])
                options.append((order, cid, frame, form, hu, cs))
    options.sort(key=lambda x: x[0])
    rows: list[dict] = []
    evidence: list[dict] = []
    rejected: Counter[str] = Counter()
    by_domain: Counter[str] = Counter()
    by_concept: Counter[str] = Counter()
    by_frame: Counter[str] = Counter()
    grammar: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    baseline_count = 0
    for _, cid, frame, form, hu, cs in options[:cfg.max_attempts]:
        if len(rows) >= cfg.target:
            break
        domain = frame["domain"]
        if (by_concept[cid] >= max_per_concept or by_frame[frame["id"]] >= max_per_frame
                or (cfg.domain_quotas and
                    (domain not in cfg.domain_quotas
                     or by_domain[domain] >= cfg.domain_quotas[domain]))):
            rejected["quota"] += 1
            continue
        key = (hu.casefold(), cs.casefold())
        if key in seen:
            rejected["duplicate"] += 1
            continue
        # The no-retrieval baseline uses the same reviewed frame and term.
        baseline_count += 1
        query = tokens(hu) - STOP
        ranked = sorted(parents, key=lambda p: (
            -len(query & (tokens(p["hu"]) - STOP)), p["id"]))
        retrieved = [p for p in ranked[:cfg.retrieval] if query & (tokens(p["hu"]) - STOP)]
        if not retrieved:
            rejected["no_train_context"] += 1
            continue
        parent = retrieved[0]
        parent_ids = [p["id"] for p in retrieved]
        concept = eligible[cid]
        ident = digest([VERSION, cfg.seed, cid, frame, form, parent_ids,
                        bundle.manifest_sha256])
        row = {**{k: parent[k] for k in (
            "source_id", "source_locator", "rights_ref", "language", "dialect", "settlement",
            "document_group", "speaker_group", "normalization_version")},
            "id": ident, "schema_version": "1.0.0", "lineage": [*parent_ids, concept["id"]],
            "provenance_type": "synthetic", "quality_status": "unreviewed",
            "hu": hu, "cs_raw": cs, "cs_text": cs, "target_origin": "synthetic",
            "source_origin": "synthetic", "split": "train", "confidence": "unknown",
            "generation_method": "modern_domain_templates", "generator_version": VERSION,
            "parent_ids": parent_ids, "modern_concept_ids": [cid]}
        if check("synthetic_pair", row):
            rejected["schema"] += 1
            continue
        seen.add(key)
        rows.append(row)
        evidence.append({"candidate_id": ident, "concept_id": cid, "concept_row_id": concept["id"],
                         "frame_id": frame["id"], "frame_review_ref": frame["review_ref"],
                         "term_review_ref": form["review_ref"], "term_origin": "proposed",
                         "context_ids": parent_ids, "domain": domain, "act": frame["act"],
                         "tense": frame["tense"], "polarity": frame["polarity"],
                         "c08_manifest_sha256": bundle.manifest_sha256})
        by_domain[domain] += 1
        by_concept[cid] += 1
        by_frame[frame["id"]] += 1
        grammar["/".join(frame[k] for k in ("act", "tense", "polarity", "number"))] += 1
    work.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, items in (("synthetic_modern_domain_candidates.jsonl", rows),
                        ("d05_evidence.jsonl", evidence)):
        data = b"".join((json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n").encode()
                        for item in items)
        (work / name).write_bytes(data)
        hashes[name] = sha(data)
    report = {"version": VERSION, "kind": "fixture" if fixture else "private_research",
              "status": "unreviewed", "count": len(rows), "eligible_concepts": len(eligible),
              "by_domain": dict(by_domain), "missing_domains": sorted(DOMAINS - set(by_domain)),
              "by_concept": dict(by_concept),
              "by_frame": dict(by_frame), "grammar": dict(grammar), "rejected": dict(rejected),
              "sample_review_ids": [r["id"] for r in rows[:20]], "sha256": hashes,
              "c08_manifest_sha256": bundle.manifest_sha256,
              "retrieval_comparison": {"grounded": len(rows), "baseline_rendered": baseline_count,
                                       "same_frame_and_term": len(rows),
                                       "quality_scores_available": False},
              "quality_gain_established": False, "bulk_scaling_allowed": False,
              "config_sha256": digest([cfg.__dict__, max_per_concept, max_per_frame,
                                       frames, realizations, clearances, parents, assignments,
                                       ancestry, registry])}
    (work / "d05_pilot.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8")
    return report
