"""Fixed paired sentence contexts from the private v1.1.0 training release.

These contexts have no substitutable slots. Reviewed lexical alignments are
required by the separate templates extractor before slot substitution is safe.
"""

import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", _normalized(text), re.UNICODE))


def load_train(release: Path) -> tuple[list[dict], str]:
    """Open only the manifest and the pinned training payload."""
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8-sig"))
    if manifest.get("version") != "v1.1.0":
        raise ValueError("expected private release v1.1.0")
    data = (release / "train.jsonl").read_bytes()
    sha = _hash(data)
    if sha != manifest["sha256"]["train"]:
        raise ValueError("training checksum mismatch")
    rows = [json.loads(line) for line in data.decode("utf-8-sig").splitlines() if line.strip()]
    if len(rows) != manifest["counts"]["train"] or not rows:
        raise ValueError("training count mismatch")
    return rows, sha


def extract_fixed(rows: list[dict], limit: int = 50) -> tuple[list[dict], dict]:
    """Keep whole pairs without inferring lexical or morphological alignment."""
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    rejected = Counter()
    seen_ids = set()
    eligible = []
    for row in rows:
        if row.get("split") != "train":
            raise ValueError("nontraining record")
        if not all(isinstance(row.get(k), str) and row[k].strip()
                   for k in ("id", "group_id", "hu", "cs_text")):
            rejected["missing_fields"] += 1
            continue
        if row["id"] in seen_ids:
            raise ValueError("duplicate training ID")
        seen_ids.add(row["id"])
        if (row.get("source_origin") != "synthetic" or row.get("target_origin") != "attested"
                or row.get("label_strength") != "weak"
                or row.get("review_basis") != "owner_directed_bulk_status"):
            rejected["unexpected_provenance"] += 1
            continue
        if row.get("model_uncertain") is not False:
            rejected["model_uncertain"] += 1
            continue
        if any(c in row[k] for k in ("hu", "cs_text") for c in "[]{}<>"):
            rejected["editorial_markup"] += 1
            continue
        if any(not 3 <= len(_tokens(row[k])) <= 40 for k in ("hu", "cs_text")):
            rejected["length"] += 1
            continue
        eligible.append(row)

    result = []
    seen_hu, seen_cs = set(), set()
    # Stable sampling independent of input order.
    for row in sorted(eligible, key=lambda r: _hash(r["id"].encode())):
        hu, cs = _normalized(row["hu"]), _normalized(row["cs_text"])
        if hu in seen_hu or cs in seen_cs:
            rejected["duplicate_sentence"] += 1
            continue
        seen_hu.add(hu)
        seen_cs.add(cs)
        result.append({
            "kind": "fixed_pair_context", "release": "v1.1.0",
            "source_id": row["id"], "source_id_kind": "release_pair_id",
            "parent_ids": [row["id"]], "group_id": row["group_id"], "split": "train",
            "hu": row["hu"], "cs_text": row["cs_text"],
            "source_origin": row["source_origin"], "target_origin": row["target_origin"],
            "source_provenance": "model_proposed_hungarian",
            "label_strength": row["label_strength"], "review_basis": row["review_basis"],
            "slot_alignment": "unreviewed",
        })
    unique = len(result)
    return result[:limit], {"input": len(rows), "eligible_before_dedup": len(eligible),
                            "unique": unique, "selected": min(unique, limit),
                            "rejected": dict(rejected)}


def retrieve(query: dict, contexts: list[dict], k: int = 3) -> list[dict]:
    """Rank by source token Jaccard, excluding the query's connected group."""
    if query.get("split") != "train" or not query.get("group_id") or not 1 <= k <= 10:
        raise ValueError("training query, group and bounded k required")
    qt = _tokens(query["hu"])
    ranked = []
    for item in contexts:
        if item.get("split") != "train" or not item.get("group_id"):
            raise ValueError("training context with group required")
        if item["group_id"] == query["group_id"] or item["source_id"] == query["id"]:
            continue
        tokens = _tokens(item["hu"])
        score = len(qt & tokens) / len(qt | tokens) if qt | tokens else 0
        if score:
            ranked.append((score, item["source_id"], item))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return [item | {"retrieval_score": score} for score, _, item in ranked[:k]]


def run(release: Path, output: Path, limit: int = 50, sample: int = 20) -> dict:
    if not 1 <= sample <= 50:
        raise ValueError("sample must be between 1 and 50")
    start = time.perf_counter()
    rows, train_sha = load_train(release)
    contexts, counts = extract_fixed(rows, limit)
    queries = sorted(rows, key=lambda r: _hash(r["id"].encode()))[:sample]
    hits = sum(bool(retrieve(q, contexts)) for q in queries)
    data = b"".join(json.dumps(c, ensure_ascii=False, sort_keys=True).encode() + b"\n"
                    for c in contexts)
    report = {"kind": "private_fixed_pair_contexts", "release": "v1.1.0",
              "train_sha256": train_sha, "contexts_sha256": _hash(data),
              "limit": limit, "counts": counts,
              "training_groups": len({r["group_id"] for r in rows}),
              "retrieval": {"queries": len(queries), "k": 3, "queries_with_hits": hits,
                            "group_exclusion": True, "method": "token_jaccard"},
              "reviewed_slot_alignments": 0, "elapsed_seconds": time.perf_counter() - start}
    output.mkdir(parents=True, exist_ok=False)
    (output / "fixed_contexts.jsonl").write_bytes(data)
    (output / "receipt.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--sample", type=int, default=20)
    args = parser.parse_args()
    print(json.dumps(run(args.release, args.output, args.limit, args.sample)))


if __name__ == "__main__":
    main()

