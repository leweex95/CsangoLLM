"""Paired benchmark orchestration using the E02 evaluation API."""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .benchmark import canonical, digest, open_split
from .metrics import assessment, chrf_pp, normalize
from .runner import Model, ModelConfig, Reviewer, prompt_for
from .runner import scores as calculate_scores


def require_model_view(rows: list[dict[str, Any]]) -> None:
    """Reject unresolved brackets before any model sees a source or reference.

    Reviewed preprocessing must resolve editorial additions first. Raw evidence
    is not inspected or modified here.
    """
    for row in rows:
        for field in ("hu", "cs_text"):
            value = row.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("empty model view")
            if "[" in value or "]" in value:
                raise ValueError("unverified_brackets")


def evaluate(
    directory: Path,
    frozen: Mapping[str, Any],
    expected_sha256: str,
    split: str,
    configs: Mapping[str, ModelConfig],
    models: Mapping[str, Model],
    *,
    reviewer: Reviewer | None = None,
    phase: str = "development",
    selected: str | None = None,
) -> dict[str, Any]:
    """Run all predeclared variants on identical examples and settings."""
    protocol = frozen["protocol"]
    if set(configs) != set(models) or set(configs) != set(protocol["comparisons"]):
        raise ValueError("provide exactly the frozen comparison variants")
    bootstrap = protocol["bootstrap"]
    if not configs or bootstrap < 0:
        raise ValueError("invalid comparison or bootstrap count")
    if digest({k: v for k, v in frozen.items() if k != "sha256"}) != expected_sha256:
        raise ValueError("frozen manifest checksum mismatch")
    if frozen.get("sha256") != expected_sha256:
        raise ValueError("frozen manifest checksum mismatch")
    for name, cfg in configs.items():
        if (
            cfg.base_model != protocol["base_model"]
            or cfg.revision != protocol["base_revision"]
            or cfg.prompt != protocol["prompt"]
            or cfg.decoding != protocol["decoding"]
            or cfg.seed != protocol["seed"]
        ):
            raise ValueError("model settings differ from frozen protocol")
        if (name == "base") != (cfg.adapter is None):
            raise ValueError("base must be unmodified; other variants require an adapter")
        prompt_for(cfg.prompt, "template validation")
    if split == "test":
        if phase != "E10" or not selected or selected not in protocol["comparisons"]:
            raise PermissionError("test sealed until E10 selection")
        # Exclusive receipt prevents accidental reruns. Keep it even if inference fails.
        with (directory / ".e10-evaluation-receipt.json").open("xb") as receipt:
            receipt.write(canonical({"manifest": expected_sha256, "selected": selected}))
    rows = open_split(directory, frozen, expected_sha256, split, phase=phase, selected=selected)
    require_model_view(rows)
    refs = [r["cs_text"] for r in rows]
    reports: dict[str, Any] = {}
    predictions: dict[str, list[str]] = {}
    for name in sorted(configs):
        cfg = configs[name]
        records = []
        hyp = []
        for row in rows:
            prompt = prompt_for(cfg.prompt, row["hu"])
            start = time.perf_counter()
            error = None
            try:
                output = models[name](prompt, cfg)
                if not isinstance(output, str):
                    raise TypeError("model output must be text")
                if not normalize(output):
                    error = "refusal"
                elif "[" in output or "]" in output:
                    raise ValueError("unverified_brackets")
            except TimeoutError:
                output, error = "", "timeout"
            except Exception:
                output, error = "", "model_error"
            latency = (time.perf_counter() - start) * 1000
            if error:
                rubric = assessment(0, [error])
            elif reviewer:
                score, errors = reviewer(row["hu"], row["cs_text"], output)
                rubric = assessment(score, errors)
            else:
                rubric = assessment(None, [])
            hyp.append(output)
            scores = calculate_scores([output], [row["cs_text"]])
            records.append(
                {
                    "record": {
                        "schema_version": "1.0.0",
                        "id": f"{name}:{row['id']}",
                        "run_id": name,
                        "example_id": row["id"],
                        "latency_ms": latency,
                        "scores": [
                            {"metric": k, "score": v, "denominator": 1} for k, v in scores.items()
                        ],
                    },
                    "group_id": row["group_id"],
                    "village": row.get("settlement") or "unknown",
                    "assessment": rubric,
                    "failure": error,
                }
            )
        predictions[name] = hyp

        def summarize(
            indices: list[int],
            hyp: list[str] = hyp,
            records: list[dict[str, Any]] = records,
        ) -> dict[str, Any]:
            scores = calculate_scores([hyp[i] for i in indices], [refs[i] for i in indices])
            subset = [records[i] for i in indices]
            reviewed = [
                r["assessment"]["semantic"]
                for r in subset
                if r["assessment"]["semantic"] is not None
            ]
            errors = Counter(e for r in subset for e in r["assessment"]["errors"])
            return {
                "count": len(indices),
                "groups": len({rows[i]["group_id"] for i in indices}),
                "scores": scores,
                "semantic_mean": sum(reviewed) / len(reviewed) if reviewed else None,
                "semantic_reviewed": len(reviewed),
                "errors": dict(sorted(errors.items())),
                "failures": sum(r["failure"] is not None for r in subset),
            }

        villages: dict[str, list[int]] = defaultdict(list)
        for i, row in enumerate(rows):
            villages[row.get("settlement") or "unknown"].append(i)
        overall = summarize(list(range(len(rows))))
        summary = {
            "schema_version": "1.0.0",
            "run_id": name,
            "dataset_version": frozen["dataset_version"],
            "split": split,
            "model_config": canonical(asdict(cfg)).decode(),
            "metrics": [
                {"metric": k, "score": v, "denominator": len(rows)}
                for k, v in overall["scores"].items()
            ],
            "latency_ms": sum(r["record"]["latency_ms"] for r in records) / len(rows),
            "limitations": [
                "Automatic metrics do not establish native authenticity.",
                "Grouped samples are not independent; small strata are unstable.",
            ],
        }
        reports[name] = {
            "summary": summary,
            "overall": overall,
            "records": records,
            "villages": {v: summarize(ix) for v, ix in sorted(villages.items())},
        }
    differences = {}
    if "base" in predictions:
        groups: dict[str, list[int]] = defaultdict(list)
        for i, row in enumerate(rows):
            groups[row["group_id"]].append(i)
        keys = sorted(groups)
        for name in sorted(set(predictions) - {"base"}):

            def delta(ix: list[int], name: str = name) -> float:
                ref = [refs[i] for i in ix]
                return chrf_pp([predictions[name][i] for i in ix], ref) - chrf_pp(
                    [predictions["base"][i] for i in ix], ref
                )

            rng = random.Random(protocol["seed"])
            samples = (
                sorted(
                    delta([i for _ in keys for i in groups[rng.choice(keys)]])
                    for _ in range(bootstrap)
                )
                if len(keys) >= 2
                else []
            )
            differences[name] = {
                "chrF++_minus_base": delta(list(range(len(rows)))),
                "group_bootstrap_95": [
                    samples[int((len(samples) - 1) * 0.025)],
                    samples[int((len(samples) - 1) * 0.975)],
                ]
                if samples
                else None,
                "groups": len(keys),
                "replicates": len(samples),
            }
    return {
        "manifest_sha256": expected_sha256,
        "protocol_sha256": digest(protocol),
        "split": split,
        "runs": reports,
        "paired": differences,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local fixture comparisons on validation")
    parser.add_argument("directory", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("fixture", type=Path, help="JSON variant -> prompt -> response")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    frozen = json.loads(args.manifest.read_text(encoding="utf-8"))
    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    p = frozen["protocol"]
    configs = {
        name: ModelConfig(
            p["base_model"],
            p["base_revision"],
            None if name == "base" else name,
            p["prompt"],
            p["decoding"],
            p["seed"],
        )
        for name in p["comparisons"]
    }

    def dummy(prompt: str, config: ModelConfig) -> str:
        return fixture[config.adapter or "base"][prompt]

    result = evaluate(
        args.directory, frozen, args.sha256, "validation", configs, dict.fromkeys(configs, dummy)
    )
    with args.output.open("xb") as out:
        out.write(canonical(result | {"run_kind": "fixture"}) + b"\n")


if __name__ == "__main__":
    main()
