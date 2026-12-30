"""Aggregate-only monitoring for E03 benchmark reports. No model or dataset access."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

# Operational warnings, not model acceptance thresholds.
DIRECTIONS = {"chrF++": 1, "TER": -1, "exact_match": 1, "lexical_f1": 1}
WARNING_CHANGE = {"chrF++": 2.0, "TER": 5.0, "exact_match": 0.05, "lexical_f1": 0.05}
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")
_SHA = re.compile(r"[0-9a-f]{64}")
_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def _identifier(value: Any) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError("invalid aggregate identifier")
    return value


def _number(value: Any) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("finite numeric value required")
    return float(value)


def _timestamp(value: Any) -> str:
    if not isinstance(value, str) or not _UTC.fullmatch(value):
        raise ValueError("UTC timestamp with seconds required")
    datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return value


def _count(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("nonnegative integer required")
    return value


def build_report(
    benchmark: Mapping[str, Any],
    model_id: str,
    *,
    run_id: str,
    run_kind: str,
    generated_at: str,
    previous: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Project one E03 run into an allowlisted aggregate. Compare identical cohorts only.

    The caller must establish the provenance and access rights of the input.
    Fixture and real runs never share a comparison history.
    """
    if run_kind not in ("fixture", "real"):
        raise ValueError("run_kind must be fixture or real")
    model_id, run_id = _identifier(model_id), _identifier(run_id)
    generated_at = _timestamp(generated_at)
    split = benchmark.get("split")
    if split != "validation":
        raise ValueError("monitoring requires validation; final test remains sealed")
    sha = benchmark.get("manifest_sha256")
    if not isinstance(sha, str) or not _SHA.fullmatch(sha):
        raise ValueError("manifest checksum required")
    run = benchmark["runs"][model_id]
    summary, overall = run["summary"], run["overall"]
    if summary["split"] != split or summary["run_id"] != model_id:
        raise ValueError("inconsistent benchmark summary")
    config = summary.get("model_config")
    if not isinstance(config, str) or not config.strip():
        raise ValueError("model configuration required")
    if benchmark.get("run_kind", run_kind) != run_kind:
        raise ValueError("run kind mismatch")
    dataset_version = _identifier(summary["dataset_version"])
    count = _count(overall["count"])
    failures = _count(overall["failures"])
    if not count or failures > count:
        raise ValueError("invalid sample or failure count")
    latency = _number(summary["latency_ms"])
    if latency < 0:
        raise ValueError("negative latency")
    metrics: dict[str, float] = {}
    for item in summary["metrics"]:
        name = item["metric"]
        if name not in DIRECTIONS or name in metrics or _count(item["denominator"]) != count:
            raise ValueError("invalid metric or denominator")
        value = _number(item["score"])
        if value < 0 or (name != "TER" and value > (100 if name == "chrF++" else 1)):
            raise ValueError("metric outside range")
        metrics[name] = value
    if not metrics:
        raise ValueError("metrics required")
    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "generated_at": generated_at,
        "run_id": run_id,
        "run_kind": run_kind,
        "model_id": model_id,
        "dataset_version": dataset_version,
        "split": split,
        "manifest_sha256": sha,
        "model_config_sha256": hashlib.sha256(config.encode("utf-8")).hexdigest(),
        "sample_count": count,
        "failures": failures,
        "latency_ms": latency,
        "metrics": metrics,
        "deltas": {},
        "alerts": [],
    }
    if previous is not None:
        cohort = ("schema_version", "run_kind", "model_id", "dataset_version", "split",
                  "manifest_sha256", "model_config_sha256", "sample_count")
        if any(previous.get(k) != report[k] for k in cohort):
            raise ValueError("incomparable monitoring cohorts")
        if _timestamp(previous.get("generated_at")) >= generated_at:
            raise ValueError("previous report must precede current report")
        old_metrics = previous["metrics"]
        if set(old_metrics) != set(metrics):
            raise ValueError("incomparable metric sets")
        for name, value in metrics.items():
            delta = value - _number(old_metrics[name])
            report["deltas"][name] = delta
            if delta * DIRECTIONS[name] <= -WARNING_CHANGE[name]:
                report["alerts"].append(
                    {"metric": name, "severity": "warning", "code": "regression"}
                )
        old_failure_rate = _count(previous["failures"]) / count
        if old_failure_rate > 1:
            raise ValueError("invalid previous failure count")
        failure_change = failures / count - old_failure_rate
        old_latency = _number(previous["latency_ms"])
        if old_latency < 0:
            raise ValueError("invalid previous latency")
        latency_change = latency - old_latency
        report["deltas"]["failure_rate"] = failure_change
        report["deltas"]["latency_ms"] = latency_change
        for name, change, limit in (
            ("failure_rate", failure_change, 0.05),
            ("latency_ms", latency_change, max(100.0, old_latency * 0.25)),
        ):
            if change >= limit or math.isclose(change, limit, rel_tol=1e-9):
                report["alerts"].append(
                    {"metric": name, "severity": "warning", "code": "regression"}
                )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create an aggregate monitoring report from E03 output"
    )
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--kind", choices=("fixture", "real"), required=True)
    parser.add_argument("--at", required=True, help="UTC time, YYYY-MM-DDTHH:MM:SSZ")
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
    previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else None
    report = build_report(benchmark, args.model, run_id=args.run_id, run_kind=args.kind,
                          generated_at=args.at, previous=previous)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
