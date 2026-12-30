"""Bounded local synthetic generation with train-only retrieval and resumable attempts."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from contracts.validate import check
from csango_llm.augmentation.quality.screen import _rights, tokens
from csango_llm.data.splits.partition import check_descendants

Row = Mapping[str, Any]


def digest(value: Any) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Config:
    seed: int = 42
    target: int = 100
    max_attempts: int = 200
    batch_size: int = 10
    retrieval: int = 3
    domain_quotas: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if min(self.target, self.max_attempts, self.batch_size) < 1:
            raise ValueError("positive target, attempts and batch size required")
        if self.retrieval < 0 or any(v < 1 for v in self.domain_quotas.values()):
            raise ValueError("invalid retrieval count or domain quota")


@dataclass(frozen=True)
class Draft:
    hu: str
    cs_text: str
    concept_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Context:
    parent: Row
    examples: tuple[Row, ...]
    lexicon: tuple[Row, ...]
    attempt: int
    seed: int
    domain: str | None


Generator = Callable[[Context], Draft | None]


def _group(ident: str, assignments: Mapping[str, Row], ancestry: Mapping[str, Sequence[str]],
           visited: frozenset[str] = frozenset()) -> set[str]:
    if ident in visited:
        raise ValueError("ancestry cycle")
    if ident in assignments:
        return {assignments[ident]["group_id"]}
    return set().union(*(_group(p, assignments, ancestry, visited | {ident})
                         for p in ancestry.get(ident, ())))


def _rank(query: str, rows: Sequence[Row], field_name: str, count: int) -> tuple[Row, ...]:
    q = tokens(query)

    def key(row: Row) -> tuple[float, str]:
        words = tokens(str(row[field_name]))
        return (-len(q & words) / max(1, len(q | words)), str(row["id"]))

    return tuple(r for r in sorted(rows, key=key)[:count] if q & tokens(str(r[field_name])))


def _write(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    temporary.replace(path)


def generate(
    *,
    parents: Sequence[Row],
    lexicon: Sequence[Row],
    concepts: Mapping[str, Row],
    assignments: Sequence[Row],
    ancestry: Mapping[str, Sequence[str]],
    registry: Mapping[str, Row],
    generator: Generator,
    generator_version: str,
    method: str,
    work: Path,
    config: Config | None = None,
    domains: Mapping[str, str] | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    """Run a local generator. Work directory must remain in authorized private storage.

    The caller supplies verified rights and frozen assignments. Outputs remain candidates
    until D06 and the separate held-out collision steward have screened them.
    """
    cfg = config or Config()
    if not generator_version or not method or not parents:
        raise ValueError("generator version, method and train parents required")
    assignment_map = {r["id"]: r for r in assignments}
    if len(assignment_map) != len(assignments):
        raise ValueError("duplicate assignment IDs")

    def safe(row: Row, contract: str, evidence: Sequence[str]) -> None:
        if check(contract, dict(row)) or row["quality_status"] != "accepted":
            raise ValueError("invalid or unreviewed input")
        if not _rights(row, registry):
            raise PermissionError("storage/training rights unverified")
        if not evidence or check_descendants(ancestry, assignments, evidence):
            raise PermissionError("input ancestry is not train-only")

    for row in parents:
        safe(row, "sentence_pair", [row["id"]])
        if row["split"] != "train" or row["target_origin"] != "attested":
            raise ValueError("parents must be attested training pairs")
    for row in lexicon:
        safe(row, "attested_lexicon", row["evidence_ids"])
        if row["provenance_type"] != "attested":
            raise ValueError("lexicon must be attested")
    for cid, row in concepts.items():
        safe(row, "modern_lexicon", row["evidence_ids"])
        if row["concept_id"] != cid or row["status"] not in ("attested", "proposed"):
            raise ValueError("invalid concept")
    if len({r["id"] for r in parents}) != len(parents):
        raise ValueError("duplicate parent IDs")

    fingerprint = digest({
        "parents": parents, "lexicon": lexicon, "concepts": concepts,
        "assignments": assignments, "ancestry": ancestry, "registry": registry,
        "config": asdict(cfg), "domains": domains, "method": method,
        "generator_version": generator_version,
    })
    state_path = work / "checkpoint.json"
    if resume:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state["fingerprint"] != fingerprint:
            raise ValueError("checkpoint inputs or generator settings changed")
    else:
        work.mkdir(parents=True, exist_ok=False)
        state = {"fingerprint": fingerprint, "attempts": 0, "candidates": [], "rejections": []}
        _write(state_path, state)
    order = sorted(parents, key=lambda r: digest([cfg.seed, r["id"]]))
    domain_map = domains or {}
    while state["attempts"] < cfg.max_attempts and len(state["candidates"]) < cfg.target:
        end = min(state["attempts"] + cfg.batch_size, cfg.max_attempts)
        while state["attempts"] < end and len(state["candidates"]) < cfg.target:
            attempt = state["attempts"]
            parent = order[attempt % len(order)]
            domain = domain_map.get(parent["id"])
            counts = Counter(domain_map.get(r["parent_ids"][0]) for r in state["candidates"])
            if cfg.domain_quotas and domain not in cfg.domain_quotas:
                state["rejections"].append({"attempt": attempt, "reason": "unknown_domain"})
            elif (domain is not None and domain in cfg.domain_quotas
                  and counts[domain] >= cfg.domain_quotas[domain]):
                state["rejections"].append({"attempt": attempt, "reason": "domain_quota"})
            else:
                groups = _group(parent["id"], assignment_map, ancestry)
                pool = [r for r in parents if r["id"] != parent["id"]
                        and not (_group(r["id"], assignment_map, ancestry) & groups)
                        and r["hu"] != parent["hu"]]
                examples = _rank(parent["hu"], pool, "hu", cfg.retrieval)
                words = tokens(parent["hu"])
                matches = tuple(r for r in sorted(lexicon, key=lambda r: r["id"])
                                if any(tokens(f["hu"]) & words for f in r["forms"]))[:cfg.retrieval]
                ctx = Context(parent, examples, matches, attempt, cfg.seed, domain)
                draft = generator(ctx)
                if (draft is None or not draft.hu.strip() or not draft.cs_text.strip()
                        or any(cid not in concepts for cid in draft.concept_ids)):
                    state["rejections"].append({"attempt": attempt, "reason": "invalid_draft"})
                else:
                    lineage = sorted({parent["id"], *(r["id"] for r in examples),
                                      *(r["id"] for r in matches),
                                      *(concepts[c]["id"] for c in draft.concept_ids)})
                    parent_ids = sorted({parent["id"], *(r["id"] for r in examples)})
                    # Dictionary evidence is retained in lineage after train-safety checks.
                    candidate = {
                        **{k: parent[k] for k in ("source_id", "source_locator", "rights_ref",
                                                "language", "dialect", "settlement",
                                                "document_group", "speaker_group",
                                                "normalization_version")},
                        "id": digest([fingerprint, attempt]), "schema_version": "1.0.0",
                        "lineage": lineage, "provenance_type": "synthetic",
                        "quality_status": "unreviewed", "hu": draft.hu, "cs_raw": draft.cs_text,
                        "cs_text": draft.cs_text, "target_origin": "synthetic",
                        "source_origin": "synthetic", "split": "train", "confidence": "unknown",
                        "generation_method": method, "generator_version": generator_version,
                        "parent_ids": [parent["id"], *(p for p in parent_ids if p != parent["id"])],
                        "modern_concept_ids": list(draft.concept_ids),
                    }
                    if check("synthetic_pair", candidate):
                        state["rejections"].append({"attempt": attempt, "reason": "schema"})
                    else:
                        state["candidates"].append(candidate)
            state["attempts"] += 1
        _write(state_path, state)
    manifest = {"fingerprint": fingerprint, "candidate_sha256": digest(state["candidates"]),
                "attempts": state["attempts"], "candidates": len(state["candidates"]),
                "rejected": len(state["rejections"]), "method": method,
                "generator_version": generator_version, "config": asdict(cfg),
                "status": "unreviewed", "target_reached": len(state["candidates"]) >= cfg.target}
    for name in ("candidates", "rejections"):
        data = b"".join(json.dumps(row, ensure_ascii=False, sort_keys=True).encode() + b"\n"
                        for row in state[name])
        output = work / (name + ".jsonl")
        temporary = output.with_suffix(".tmp")
        temporary.write_bytes(data)
        temporary.replace(output)
        manifest[name + "_file_sha256"] = hashlib.sha256(data).hexdigest()
    _write(work / "manifest.json", manifest)
    return manifest
