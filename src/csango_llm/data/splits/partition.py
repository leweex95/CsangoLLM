"""Group reviewed pairs before splitting. All IDs and text inputs remain local."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from itertools import product
from pathlib import Path
from typing import Any

SPLITS = ("train", "validation", "test")
VERSION = "b07-v2"


def _bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _hash(value: Any) -> str:
    return hashlib.sha256(_bytes(value)).hexdigest()


def _file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _jsonl(rows: Sequence[Mapping[str, Any]]) -> bytes:
    return b"".join(_bytes(row) + b"\n" for row in rows)


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


@dataclass(frozen=True)
class SplitConfig:
    seed: int = 42
    ratios: tuple[float, float, float] = (0.8, 0.1, 0.1)
    min_groups: int = 3
    near_threshold: float = 0.9
    review_threshold: float = 0.8
    min_near_chars: int = 12

    def __post_init__(self) -> None:
        if len(self.ratios) != 3 or any(r <= 0 for r in self.ratios):
            raise ValueError("three positive ratios required")
        if abs(sum(self.ratios) - 1) > 1e-8:
            raise ValueError("ratios must sum to one")
        if self.min_groups < 3 or self.min_near_chars < 1:
            raise ValueError("invalid minimum group or text length")
        if not 0 < self.review_threshold <= self.near_threshold <= 1:
            raise ValueError("invalid similarity thresholds")


class _Groups:
    def __init__(self, ids: Sequence[str]) -> None:
        self.parent = {i: i for i in ids}

    def root(self, i: str) -> str:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, a: str, b: str) -> None:
        a, b = self.root(a), self.root(b)
        if a != b:
            self.parent[max(a, b)] = min(a, b)


@dataclass
class Release:
    assignments: list[dict[str, Any]]
    manifest: dict[str, Any]
    audit: dict[str, Any]


def partition(
    records: Sequence[Mapping[str, Any]],
    dataset_version: str,
    config: SplitConfig | None = None,
    *,
    session_groups: Mapping[str, str] | None = None,
    frozen: Release | None = None,
) -> Release:
    """Partition accepted attested pairs. Group IDs must be globally scoped.

    Frozen releases must be supplied with all original records unchanged. A new
    bridge between frozen groups fails closed, even if their splits agree.
    Session IDs are supplied separately because A02 v1 has no session field.
    """
    return _partition(records, dataset_version, config, session_groups, frozen, source_only=False)


def partition_source(
    records: Sequence[Mapping[str, Any]],
    dataset_version: str,
    config: SplitConfig | None = None,
    *,
    session_groups: Mapping[str, str] | None = None,
    frozen: Release | None = None,
) -> Release:
    """Partition A02 transcripts without asserting alignment or training rights."""
    return _partition(records, dataset_version, config, session_groups, frozen, source_only=True)


def _partition(
    records: Sequence[Mapping[str, Any]],
    dataset_version: str,
    config: SplitConfig | None,
    session_groups: Mapping[str, str] | None,
    frozen: Release | None,
    *,
    source_only: bool,
) -> Release:
    cfg = config or SplitConfig()
    sessions = dict(session_groups or {})
    if not dataset_version:
        raise ValueError("dataset_version required")
    by_id: dict[str, Mapping[str, Any]] = {}
    for r in records:
        i = r.get("id")
        if not isinstance(i, str) or not i or i in by_id:
            raise ValueError("missing or duplicate record id")
        text_fields = ("readable",) if source_only else ("hu", "cs_text")
        for field in ("source_id", "source_locator", "rights_ref", *text_fields):
            if not isinstance(r.get(field), str) or not r[field].strip():
                raise ValueError(f"{i}: missing {field}")
        by_id[i] = r
    if set(sessions) - set(by_id) or any(not v for v in sessions.values()):
        raise ValueError("invalid session mapping")
    hashes = {i: _hash(dict(by_id[i])) for i in sorted(by_id)}
    previous: dict[str, dict[str, Any]] = {}
    if frozen:
        if frozen.manifest.get("input_kind", "sentence_pair") != (
            "raw_transcript" if source_only else "sentence_pair"
        ):
            raise ValueError("frozen input kind changed")
        if (
            _file_hash(_jsonl(frozen.assignments)) != frozen.manifest["assignment_sha256"]
            or _file_hash(_bytes(frozen.audit) + b"\n") != frozen.manifest["audit_sha256"]
        ):
            raise ValueError("frozen release checksum mismatch")
        if frozen.manifest["config"] != json.loads(_bytes(asdict(cfg))):
            raise ValueError("frozen configuration changed")
        for i, digest in frozen.manifest["record_hashes"].items():
            if hashes.get(i) != digest or sessions.get(i) != frozen.manifest["sessions"].get(i):
                raise ValueError(f"frozen record changed or missing: {i}")
        previous = {a["id"]: a for a in frozen.assignments}
    exclusions = []
    eligible = []
    for i, r in sorted(by_id.items()):
        if source_only:
            eligible_record = r.get("provenance_type") == "attested" and r.get(
                "quality_status"
            ) in ("accepted", "unreviewed", "uncertain")
        else:
            eligible_record = (
                r.get("quality_status") == "accepted"
                and r.get("provenance_type") == "attested"
                and r.get("source_origin") == "attested"
                and r.get("target_origin") == "attested"
            )
        if not eligible_record:
            exclusions.append({"id": i, "reason": "ineligible provenance or quality"})
        else:
            eligible.append(i)
    if set(previous) - set(eligible):
        raise ValueError("frozen assignments no longer eligible")
    groups = _Groups(eligible)
    links: dict[tuple[str, str], str] = {}
    source_members: dict[str, list[str]] = defaultdict(list)
    unknown_sources = set()
    for i in eligible:
        r = by_id[i]
        source_members[r["source_id"]].append(i)
        keys = [(kind, r.get(kind)) for kind in ("speaker_group", "document_group")]
        keys.append(("session", sessions.get(i)))
        if not any(value for _, value in keys):
            unknown_sources.add(r["source_id"])
        for kind, value in keys:
            if value:
                key = (kind, value)
                groups.join(i, links.setdefault(key, i))
    for source in sorted(unknown_sources):
        ids = source_members[source]
        for i in ids[1:]:
            groups.join(ids[0], i)
    exact = []
    near = []
    review = []
    fields = ("readable",) if source_only else ("hu", "cs_text")
    texts = {i: tuple(_normalize(by_id[i][field]) for field in fields) for i in eligible}
    # Pairwise comparison is intended for the bounded PoC. No raw text in audits.
    for pos, a in enumerate(eligible):
        for b in eligible[pos + 1 :]:
            scores = []
            is_exact = False
            for x, y in zip(texts[a], texts[b], strict=True):
                if x == y:
                    is_exact = True
                    scores.append(1.0)
                elif min(len(x), len(y)) >= cfg.min_near_chars:
                    matcher = SequenceMatcher(None, x, y, autojunk=False)
                    if matcher.quick_ratio() >= cfg.review_threshold:
                        scores.append(matcher.ratio())
            score = max(scores, default=0.0)
            if is_exact:
                exact.append([a, b])
                groups.join(a, b)
            elif score >= cfg.near_threshold:
                near.append([a, b, round(score, 6)])
                groups.join(a, b)
            elif score >= cfg.review_threshold:
                review.append([a, b, round(score, 6)])
    members: dict[str, list[str]] = defaultdict(list)
    for i in eligible:
        members[groups.root(i)].append(i)
    ordered = sorted(members.values(), key=lambda m: (-len(m), _hash([cfg.seed, m])))
    assigned: dict[str, dict[str, Any]] = {}
    counts: Counter[str] = Counter()
    villages: Counter[tuple[str, str]] = Counter()
    totals = Counter(by_id[i].get("settlement") or "unknown" for i in eligible)
    pending = []

    def place(m: list[str], gid: str, split: str) -> None:
        for i in m:
            assigned[i] = {"group_id": gid, "split": split}
            counts[split] += 1
            villages[split, by_id[i].get("settlement") or "unknown"] += 1

    for m in ordered:
        old = {(previous[i]["group_id"], previous[i]["split"]) for i in m if i in previous}
        if len(old) > 1:
            raise ValueError("new records connect frozen groups; create a new major release")
        if old:
            gid, split = next(iter(old))
            place(m, gid, split)
        else:
            pending.append(m)
    if len(ordered) < cfg.min_groups and not previous:
        for m in pending:
            place(m, "g-" + _hash(m)[:24], "train")
    elif source_only and not previous and len(pending) <= 8:
        # Small source inventories permit an exhaustive allocation. This avoids
        # greedy choices missing the 100-candidate holdout when groups permit it.
        village_vectors = [
            Counter(by_id[i].get("settlement") or "unknown" for i in m) for m in pending
        ]

        def allocation_score(splits: tuple[str, ...]) -> tuple[int, float, str]:
            sizes: Counter[str] = Counter()
            local_counts: Counter[tuple[str, str]] = Counter()
            for m, vector, split in zip(pending, village_vectors, splits, strict=True):
                sizes[split] += len(m)
                for village, n in vector.items():
                    local_counts[split, village] += n
            if any(not sizes[s] for s in SPLITS):
                return (101, float("inf"), "")
            loss = 0.0
            for split, ratio in zip(SPLITS, cfg.ratios, strict=True):
                target = len(eligible) * ratio
                loss += (sizes[split] - target) ** 2 / max(target, 1)
                for village, total in totals.items():
                    vt = total * ratio
                    loss += (local_counts[split, village] - vt) ** 2 / max(vt, 1)
            return (max(0, 100 - sizes["test"]), loss, _hash([cfg.seed, splits]))

        best = min(product(SPLITS, repeat=len(pending)), key=allocation_score)
        for m, split in zip(pending, best, strict=True):
            place(m, "g-" + _hash(m)[:24], split)
    else:
        for index, m in enumerate(pending):
            empty = [s for s in SPLITS if not counts[s]]
            remaining = len(pending) - index
            choices = empty if empty and remaining <= len(empty) else list(SPLITS)
            local = Counter(by_id[i].get("settlement") or "unknown" for i in m)

            def cost(s: str, m: list[str] = m, local: Counter[str] = local) -> tuple[float, str]:
                ratio = cfg.ratios[SPLITS.index(s)]
                target = len(eligible) * ratio
                delta = ((counts[s] + len(m) - target) ** 2 - (counts[s] - target) ** 2) / max(
                    target, 1
                )
                for village, n in local.items():
                    vt = totals[village] * ratio
                    delta += (
                        (villages[s, village] + n - vt) ** 2 - (villages[s, village] - vt) ** 2
                    ) / max(vt, 1)
                return delta, _hash([cfg.seed, m, s])

            place(m, "g-" + _hash(m)[:24], min(choices, key=cost))
    output = []
    for i in eligible:
        r = by_id[i]
        a = {
            k: r.get(k)
            for k in (
                "id",
                "source_id",
                "source_locator",
                "lineage",
                "rights_ref",
                "language",
                "dialect",
                "settlement",
                "provenance_type",
                "document_group",
                "speaker_group",
                "quality_status",
            )
        }
        a.update(schema_version="1.0.0", dataset_version=dataset_version, **assigned[i])
        output.append(a)
    group_splits: dict[str, set[str]] = defaultdict(set)
    for a in output:
        group_splits[a["group_id"]].add(a["split"])
    crossing = [g for g, splits in group_splits.items() if len(splits) > 1]
    if crossing:
        raise ValueError("cross-split group")
    unresolved_cross = [p for p in review if assigned[p[0]]["split"] != assigned[p[1]]["split"]]
    audit = {
        "exact_links": exact,
        "near_links": near,
        "review_candidates": review,
        "cross_split_review_candidates": unresolved_cross,
        "cross_split_groups": crossing,
        "confirmed_cross_split_duplicates": 0,
        "exclusions": exclusions,
        "counts": {s: counts[s] for s in SPLITS},
        "village_counts": {v: {s: villages[s, v] for s in SPLITS} for v in sorted(totals)},
        "group_count": len(ordered),
        "minimum_groups_met": len(ordered) >= cfg.min_groups,
        "authentic_test_target": 100,
        "authentic_test_count": 0 if source_only else counts["test"],
        "test_candidate_count": counts["test"],
        "test_target_met": counts["test"] >= 100,
    }
    manifest = {
        "algorithm": VERSION,
        "input_kind": "raw_transcript" if source_only else "sentence_pair",
        "dataset_version": dataset_version,
        "config": json.loads(_bytes(asdict(cfg))),
        "record_hashes": hashes,
        "sessions": dict(sorted(sessions.items())),
        "input_sha256": _hash(hashes),
        "source_sha256": {
            source: _hash({i: hashes[i] for i in sorted(by_id) if by_id[i]["source_id"] == source})
            for source in sorted({r["source_id"] for r in by_id.values()})
        },
        "assignment_sha256": _file_hash(_jsonl(output)),
        "audit_sha256": _file_hash(_bytes(audit) + b"\n"),
        "frozen_parent_sha256": _hash(frozen.manifest) if frozen else None,
    }
    return Release(output, manifest, audit)


def check_descendants(
    parent_ids: Mapping[str, Sequence[str]],
    assignments: Sequence[Mapping[str, Any]],
    roots: Sequence[str],
) -> list[str]:
    """Return violations for proposed training descendants. Unknown ancestry fails closed."""
    split = {a["id"]: a["split"] for a in assignments}
    problems = []

    def visit(i: str, path: set[str]) -> None:
        if i in path:
            problems.append(f"cycle: {i}")
        elif i in split and i in parent_ids:
            problems.append(f"ambiguous ancestry id: {i}")
        elif i in split:
            if split[i] != "train":
                problems.append(f"held-out ancestor: {i}")
        elif not parent_ids.get(i):
            problems.append(f"unknown or parentless: {i}")
        else:
            for parent in parent_ids[i]:
                visit(parent, path | {i})

    for root in sorted(set(roots)):
        visit(root, set())
    return sorted(set(problems))


def write_release(release: Release, directory: Path) -> None:
    """Write a new private release directory; never overwrite a frozen release."""
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "split_assignment.jsonl").write_bytes(_jsonl(release.assignments))
    (directory / "split_manifest.json").write_bytes(_bytes(release.manifest) + b"\n")
    (directory / "group_duplicate_audit.json").write_bytes(_bytes(release.audit) + b"\n")
