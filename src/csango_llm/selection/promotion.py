"""Compare paired validation predictions using a predeclared local policy."""

import argparse
import hashlib
import json
import math
import random
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from string import Formatter

from csango_llm.evaluation.metrics import chrf_pp
from csango_llm.training.research_data import load


def _prompt(template: str, source: str) -> str:
    fields = [field for _, field, _, _ in Formatter().parse(template) if field is not None]
    if fields != ["source"] or "{source}" not in template:
        raise ValueError("prompt requires one plain source field")
    return template.format(source=source)


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def collect(
    snapshot: Path, identity: str, protocol: dict, infer: Callable[[str, dict], str]
) -> dict:
    """Run one model against validation only with the shared decoding protocol."""
    _, rows, data = load(snapshot / "manifest.json")
    if not rows or not identity:
        raise ValueError("paired validation and model identity required")
    records = []
    for row in rows:
        prompt = _prompt(protocol["prompt"], row["hu"])
        start = time.perf_counter()
        try:
            output = infer(prompt, protocol["decoding"])
            if not isinstance(output, str):
                raise TypeError("expected text")
            failed = not output.strip()
        except Exception:
            output, failed = "", True
        records.append(
            {
                "id": row["id"],
                "output": output,
                "failed": failed,
                "latency_ms": (time.perf_counter() - start) * 1000,
            }
        )
    return {
        "model_identity": identity,
        "protocol": protocol,
        "manifest_sha256": data["manifest_sha256"],
        "records": records,
    }


def compare(snapshot: Path, champion: dict, candidates: list[dict], policy: dict) -> dict:
    """Return aggregate decisions only. Prediction envelopes remain private."""
    _, rows, data = load(snapshot / "manifest.json")
    if not rows:
        raise ValueError("paired validation required")
    gain = float(policy["minimum_gain"])
    trials = int(policy["bootstrap"])
    seed = int(policy["seed"])
    if not math.isfinite(gain) or gain < 0 or not 100 <= trials <= 10000:
        raise ValueError("invalid predeclared policy")
    protocol = champion["protocol"]
    if not isinstance(protocol, dict) or not protocol:
        raise ValueError("decoding and prompt protocol required")
    ids = {r["id"] for r in rows}

    def unpack(run: dict) -> dict:
        if (
            run["manifest_sha256"] != data["manifest_sha256"]
            or run["protocol"] != protocol
            or not run["model_identity"]
        ):
            raise ValueError("incomparable evaluation")
        records = run["records"]
        indexed = {r["id"]: r for r in records}
        if len(indexed) != len(records) or set(indexed) != ids:
            raise ValueError("predictions must cover exactly the paired validation IDs")
        for r in records:
            if (
                not isinstance(r["output"], str)
                or type(r["failed"]) is not bool
                or not math.isfinite(r["latency_ms"])
                or r["latency_ms"] < 0
            ):
                raise ValueError("invalid prediction")
        return indexed

    base = unpack(champion)
    identities = [champion["model_identity"]] + [c["model_identity"] for c in candidates]
    if len(set(identities)) != len(identities):
        raise ValueError("duplicate model identity")
    groups: dict[str, list[int]] = defaultdict(list)
    slices: dict[str, list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        groups[row["group_id"]].append(i)
        slices[row.get("settlement") or "unknown"].append(i)
    keys = sorted(groups)

    def summarize(records: dict) -> dict:
        ordered = [records[r["id"]] for r in rows]
        scores = [
            chrf_pp([p["output"] if not p["failed"] else ""], [r["cs_text"]])
            for p, r in zip(ordered, rows, strict=True)
        ]
        return {
            "scores": scores,
            "mean": sum(scores) / len(scores),
            "failures": sum(p["failed"] for p in ordered),
            "latency_ms": sum(p["latency_ms"] for p in ordered) / len(ordered),
        }

    base_stats = summarize(base)
    results = []
    for candidate in candidates:
        stats = summarize(unpack(candidate))
        diffs = [a - b for a, b in zip(stats["scores"], base_stats["scores"], strict=True)]
        delta = sum(diffs) / len(diffs)
        rng = random.Random(seed)
        samples = []
        if len(keys) >= 2:
            for _ in range(trials):
                indices = [i for _ in keys for i in groups[rng.choice(keys)]]
                samples.append(sum(diffs[i] for i in indices) / len(indices))
        samples.sort()
        lower = samples[int(0.025 * (len(samples) - 1))] if samples else None
        upper = samples[int(0.975 * (len(samples) - 1))] if samples else None
        eligible = (
            delta >= gain
            and lower is not None
            and lower > 0
            and stats["failures"] <= base_stats["failures"]
        )
        results.append(
            {
                "model_identity": candidate["model_identity"],
                "eligible": eligible,
                "macro_sentence_chrf_delta": delta,
                "interval_95": [lower, upper],
                "failures": stats["failures"],
                "latency_delta_ms": stats["latency_ms"] - base_stats["latency_ms"],
                "slice_deltas": {
                    name: {"count": len(ix), "delta": sum(diffs[i] for i in ix) / len(ix)}
                    for name, ix in sorted(slices.items())
                },
            }
        )
    winners = sorted(
        (r for r in results if r["eligible"]),
        key=lambda r: (-r["macro_sentence_chrf_delta"], r["model_identity"]),
    )
    return {
        "schema_version": "1.0.0",
        "split": "validation",
        "reference_origin": "weak",
        "manifest_sha256": data["manifest_sha256"],
        "protocol_sha256": digest(protocol),
        "policy_sha256": digest(policy),
        "count": len(rows),
        "groups": len(keys),
        "champion": champion["model_identity"],
        "champion_score": base_stats["mean"],
        "champion_failures": base_stats["failures"],
        "candidates": results,
        "selected": winners[0]["model_identity"] if winners else None,
        "decision": "promote_local" if winners else "retain_champion",
        "rationale": "Paired sentence chrF++ with grouped bootstrap. References are weak.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "champion", "policy", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--candidate", type=Path, action="append", required=True)
    args = parser.parse_args()

    def read(path: Path) -> dict:
        return json.loads(path.read_bytes())

    report = compare(
        args.snapshot, read(args.champion), [read(p) for p in args.candidate], read(args.policy)
    )
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
