"""Verify stored QLoRA and benchmark evidence without loading models or datasets."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_SHA = re.compile(r"[0-9a-f]{64}")
_COMMIT = re.compile(r"[0-9a-f]{40}")


def _sha(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA.fullmatch(value))


def _commit(value: Any) -> bool:
    return isinstance(value, str) and bool(_COMMIT.fullmatch(value))


def _finite(value: Any) -> bool:
    return type(value) in (float, int) and math.isfinite(value)


def _digest(value: Any) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def verify_exports(directory: Path, hashes: Mapping[str, Any]) -> bool:
    """Verify every declared export, rejecting paths outside the authorized directory."""
    if not directory.is_dir() or not {
        "adapter_model.safetensors", "adapter_config.json"
    } <= hashes.keys():
        return False
    root = directory.resolve()
    for name, expected in hashes.items():
        if not isinstance(name, str) or not _sha(expected) or Path(name).is_absolute():
            return False
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            return False
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            return False
    return True


def audit(
    training: Mapping[str, Any],
    benchmark: Mapping[str, Any],
    evidence: Mapping[str, Any],
    adapter_directory: Path,
    *,
    variant: str,
) -> dict[str, Any]:
    """Check supplied artifacts and record unresolved attestations. Never certify a release."""
    checks: dict[str, bool] = {}
    identity = training.get("identity", {})
    config = identity.get("config", {})
    data = identity.get("data", {})
    checks["real_training"] = identity.get("mode") in ("authentic", "mixed")
    checks["code_identity"] = (
        _commit(evidence.get("code_commit"))
        and _sha(identity.get("runner_sha256"))
        and evidence.get("runner_sha256") == identity.get("runner_sha256")
    )
    checks["model_identity"] = bool(config.get("model_id")) and _commit(config.get("revision"))
    checks["seed"] = type(config.get("seed")) is int
    split_hashes = data.get("split_sha256", {})
    checks["training_data_hashes"] = (
        _sha(data.get("manifest_sha256")) and _sha(data.get("schema_sha256"))
        and all(_sha(split_hashes.get(s)) for s in ("train", "validation"))
        and evidence.get("training_manifest_sha256") == data.get("manifest_sha256")
        and evidence.get("validation_sha256") == split_hashes.get("validation")
    )
    checks["runtime"] = (
        all(isinstance(training.get("versions", {}).get(k), str)
            and bool(training["versions"][k]) for k in ("torch", "transformers", "peft",
                                                        "bitsandbytes", "accelerate", "jsonschema"))
        and bool(training.get("gpu")) and bool(training.get("cuda"))
        and _finite(training.get("elapsed_seconds")) and training["elapsed_seconds"] > 0
        and type(training.get("peak_allocated_bytes")) is int
        and training["peak_allocated_bytes"] > 0
    )
    losses = training.get("losses", [])
    checks["training_logs"] = (
        isinstance(losses, list) and bool(losses) and all(_finite(x) for x in losses)
        and _finite(training.get("training_loss")) and _finite(training.get("validation_loss"))
        and training.get("adapter_updated") is True
    )
    checks["checkpoint_reload"] = (
        training.get("checkpoint_reloaded") is True
        and type(training.get("inference_new_tokens")) is int
        and training["inference_new_tokens"] > 0
    )
    checks["export_hashes"] = verify_exports(adapter_directory, training.get("export_sha256", {}))
    checks["checkpoint_hashes_recorded"] = (
        bool(training.get("checkpoint_sha256"))
        and all(_sha(v) for v in training["checkpoint_sha256"].values())
    )
    checks["benchmark_identity"] = (
        _sha(benchmark.get("manifest_sha256"))
        and benchmark.get("manifest_sha256") == evidence.get("benchmark_manifest_sha256")
        and _sha(benchmark.get("protocol_sha256"))
        and isinstance(evidence.get("protocol"), dict)
        and _digest(evidence["protocol"]) == benchmark.get("protocol_sha256")
    )
    run = benchmark.get("runs", {}).get(variant, {})
    summary = run.get("summary", {})
    protocol = evidence.get("protocol", {})
    try:
        model_config = json.loads(summary.get("model_config", ""))
    except (ValueError, TypeError):
        model_config = {}
    if not isinstance(model_config, dict):
        model_config = {}
    checks["model_and_prompt_match"] = (
        bool(config.get("model_id")) and model_config.get("base_model") == config.get("model_id")
        and model_config.get("revision") == config.get("revision")
        and model_config.get("seed") == config.get("seed")
        and model_config.get("prompt") == protocol.get("prompt")
        and model_config.get("decoding") == protocol.get("decoding")
        and model_config.get("seed") == protocol.get("seed")
        and protocol.get("base_model") == config.get("model_id")
        and protocol.get("base_revision") == config.get("revision")
        and bool(model_config.get("adapter"))
        and model_config.get("adapter") == evidence.get("adapter_reference")
        and evidence.get("adapter_export_sha256") == _digest(training.get("export_sha256", {}))
        and _sha(evidence.get("training_prompt_sha256"))
    )
    records = run.get("records", [])
    overall = run.get("overall", {})
    count = overall.get("count")
    checks["aggregate_counts"] = (
        type(count) is int and count > 0 and isinstance(records, list) and len(records) == count
        and overall.get("failures") == sum(r.get("failure") is not None for r in records)
        and all(r.get("record", {}).get("run_id") == variant for r in records)
        and len({r.get("record", {}).get("example_id") for r in records}) == count
        and all(r.get("record", {}).get("example_id") for r in records)
    )
    metric_rows = summary.get("metrics", [])
    checks["metric_reconciliation"] = (
        type(count) is int and count > 0 and bool(metric_rows)
        and all(m.get("denominator") == count and _finite(m.get("score"))
                and overall.get("scores", {}).get(m.get("metric")) == m.get("score")
                for m in metric_rows)
        and all(all(s.get("denominator") == 1 and _finite(s.get("score"))
                    for s in r.get("record", {}).get("scores", [])) for r in records)
    )
    latencies = [r.get("record", {}).get("latency_ms") for r in records]
    checks["latency_reconciliation"] = (
        bool(latencies) and all(_finite(x) and x >= 0 for x in latencies)
        and _finite(summary.get("latency_ms"))
        and math.isclose(sum(latencies) / len(latencies), summary["latency_ms"], rel_tol=1e-8)
    )
    if variant != "base":
        base = benchmark.get("runs", {}).get("base", {}).get("overall", {}).get("scores", {})
        delta = benchmark.get("paired", {}).get(variant, {}).get("chrF++_minus_base")
        score = overall.get("scores", {}).get("chrF++")
        checks["paired_reconciliation"] = (
            _finite(delta) and _finite(score) and _finite(base.get("chrF++"))
            and math.isclose(delta, score - base["chrF++"], abs_tol=1e-8)
        )
    else:
        delta = None
    checks["selection_and_seal"] = (
        evidence.get("selection_split") == "validation"
        and evidence.get("selected_variant") == variant
        and (benchmark.get("split") == "validation"
             or (benchmark.get("split") == "test" and _sha(evidence.get("e10_receipt_sha256"))))
        and summary.get("split") == benchmark.get("split")
    )
    checks["real_benchmark"] = benchmark.get("run_kind") == "real"
    checks["rights_and_inference_review"] = all(
        evidence.get(k) is True for k in
        ("evaluation_rights_reviewed", "model_license_reviewed", "f06_identity_verified")
    )
    checks["comparison_notes_reviewed"] = evidence.get("comparison_notes_reviewed") is True
    paired_delta = (
        float(delta)
        if isinstance(delta, (int, float)) and not isinstance(delta, bool) and math.isfinite(delta)
        else None
    )
    return {
        "schema_version": "1.0.0",
        "status": "checks_passed" if all(checks.values()) else "blocked",
        "checks": checks,
        "blockers": [name for name, passed in checks.items() if not passed],
        "paired_chrf_delta": paired_delta,
        "non_improvement": paired_delta <= 0 if paired_delta is not None else None,
        "limitations": [
            "Evidence attestations require independent custodian review.",
            "Stored aggregate scores are reconciled, not recomputed from private predictions.",
            "Checkpoint reload is reported by the runner; hardware can affect reproducibility.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit authorized stored training and evaluation evidence"
    )
    parser.add_argument("training_report", type=Path)
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("adapter_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--variant", required=True)
    args = parser.parse_args()
    def read(path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8"))
    result = audit(read(args.training_report), read(args.benchmark), read(args.evidence),
                   args.adapter_directory, variant=args.variant)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
