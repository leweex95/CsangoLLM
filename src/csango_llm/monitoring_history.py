"""Local append-only aggregate history for authorized E03 validation runs."""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from csango_llm.monitoring import build_report

COHORT_FIELDS = (
    "schema_version", "run_kind", "model_id", "dataset_version", "split",
    "manifest_sha256", "model_config_sha256", "sample_count",
)
FIELDS = set(COHORT_FIELDS) | {
    "generated_at", "run_id", "failures", "latency_ms", "metrics", "deltas", "alerts",
}


def cohort(report: Mapping[str, Any]) -> tuple[Any, ...]:
    """Use exactly the comparison dimensions shared with the monitoring UI."""
    return tuple(report[k] for k in COHORT_FIELDS) + (tuple(sorted(report["metrics"])),)


def validate_history(history: Any, kind: str) -> list[dict[str, Any]]:
    """Reject non-aggregate or ambiguous persisted receipts before reuse."""
    if kind not in ("fixture", "real") or not isinstance(history, list):
        raise ValueError("invalid history or kind")
    seen: set[str] = set()
    for r in history:
        if not isinstance(r, dict) or set(r) != FIELDS or r.get("run_kind") != kind:
            raise ValueError("invalid aggregate receipt fields or kind")
        # Reconstruct the allowlisted projection through the same validation as E03.
        metrics = r["metrics"]
        if not isinstance(metrics, dict) or not metrics:
            raise ValueError("invalid history metrics")
        benchmark = {
            "run_kind": kind, "split": r["split"], "manifest_sha256": r["manifest_sha256"],
            "runs": {r["model_id"]: {
                "summary": {"split": r["split"], "run_id": r["model_id"],
                            "model_config": "history-validation",
                            "dataset_version": r["dataset_version"],
                            "latency_ms": r["latency_ms"],
                            "metrics": [{"metric": k, "score": v, "denominator": r["sample_count"]}
                                        for k, v in metrics.items()]},
                "overall": {"count": r["sample_count"], "failures": r["failures"]},
            }},
        }
        projected = build_report(benchmark, r["model_id"], run_id=r["run_id"], run_kind=kind,
                                 generated_at=r["generated_at"])
        sha = r["model_config_sha256"]
        if (r["schema_version"] != projected["schema_version"] or not isinstance(sha, str)
                or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha)):
            raise ValueError("invalid history schema or configuration hash")
        deltas = r["deltas"]
        allowed = set(metrics) | {"failure_rate", "latency_ms"}
        if not isinstance(deltas, dict) or not set(deltas) <= allowed:
            raise ValueError("invalid history deltas")
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in deltas.values()):
            raise ValueError("invalid history delta values")
        alerts = r["alerts"]
        if not isinstance(alerts, list) or any(
            not isinstance(a, dict) or set(a) != {"metric", "severity", "code"}
            or a["metric"] not in allowed or a["severity"] != "warning" or a["code"] != "regression"
            for a in alerts
        ):
            raise ValueError("invalid history alerts")
        if r["run_id"] in seen:
            raise ValueError("duplicate history run")
        seen.add(r["run_id"])
    return sorted(history, key=lambda r: r["generated_at"])


def append_report(history: Any, benchmark: Mapping[str, Any], model_id: str, *, run_id: str,
                  run_kind: str, generated_at: str) -> list[dict[str, Any]]:
    """Return a new history. Identical retries are idempotent; conflicting IDs fail."""
    rows = validate_history(history, run_kind)
    current = build_report(benchmark, model_id, run_id=run_id, run_kind=run_kind,
                           generated_at=generated_at)
    existing = next((r for r in rows if r["run_id"] == run_id), None)
    if existing is not None:
        if any(existing[k] != current[k] for k in FIELDS - {"deltas", "alerts"}):
            raise ValueError("run ID already exists with different content")
        return rows
    comparable = [r for r in rows if cohort(r) == cohort(current)]
    if comparable:
        previous = comparable[-1]
        current = build_report(benchmark, model_id, run_id=run_id, run_kind=run_kind,
                               generated_at=generated_at, previous=previous)
    return sorted([*rows, current], key=lambda r: r["generated_at"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a new local aggregate monitoring history")
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("output", type=Path, help="New output file, must not already exist")
    parser.add_argument("--history", type=Path, help="Existing aggregate history, read only")
    parser.add_argument("--model", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--kind", required=True, choices=("fixture", "real"))
    parser.add_argument("--at", required=True, help="UTC timestamp with seconds")
    args = parser.parse_args()
    history = json.loads(args.history.read_text(encoding="utf-8")) if args.history else []
    benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
    rows = append_report(history, benchmark, args.model, run_id=args.run_id,
                         run_kind=args.kind, generated_at=args.at)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(rows, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
