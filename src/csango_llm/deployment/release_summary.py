"""Project private receipts onto a restricted stakeholder summary."""

import argparse
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path


def summary(selection: dict, drift: dict | None, deployment: dict | None, *,
            dataset_version: str | None = None, trigger: str = "drift") -> dict:
    def identity(value: object) -> str:
        if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
            raise ValueError("invalid identity")
        return value

    if trigger not in ("manual", "drift") or (trigger == "drift") != (drift is not None):
        raise ValueError("invalid selection trigger")
    version = drift["new_version"] if drift is not None else dataset_version
    if dataset_version is not None and dataset_version != version:
        raise ValueError("dataset version differs")
    if not isinstance(version, str) or not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        raise ValueError("invalid dataset version")
    decision = selection["decision"]
    if decision not in ("promote_local", "retain_champion"):
        raise ValueError("invalid decision")
    chosen = selection["selected"]
    if (decision == "promote_local") != (chosen is not None):
        raise ValueError("inconsistent selection")
    candidate = next((r for r in selection["candidates"] if r["model_identity"] == chosen), None)
    if chosen and (not candidate or not candidate["eligible"]):
        raise ValueError("invalid selected candidate")

    def number(value: object) -> float:
        if (
            not isinstance(value, int | float)
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ValueError("invalid metric")
        return float(value)

    count, groups = selection["count"], selection["groups"]
    if type(count) is not int or type(groups) is not int or not 0 < groups <= count:
        raise ValueError("invalid validation counts")
    status = deployment["status"] if deployment else "unavailable"
    if drift is not None and type(drift.get("retrain")) is not bool:
        raise ValueError("invalid drift decision")
    if status not in ("active", "failed", "unchanged", "unavailable", "pending"):
        raise ValueError("invalid deployment status")
    baseline_kind = selection.get("baseline_kind", "local_champion")
    if baseline_kind not in ("local_champion", "unadapted_default"):
        raise ValueError("invalid baseline kind")
    release = deployment.get("release") if deployment else None
    previous = deployment.get("previous") if deployment else None
    return {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset_version": version,
        "decision": decision,
        "champion": identity(selection["champion"]),
        "selected": identity(chosen) if chosen else None,
        "validation_count": count,
        "validation_groups": groups,
        "chrf_delta": number(candidate["macro_sentence_chrf_delta"]) if candidate else None,
        "latency_delta_ms": number(candidate["latency_delta_ms"]) if candidate else None,
        "trigger": trigger,
        "retrain": drift["retrain"] if drift is not None else None,
        "baseline_kind": baseline_kind,
        "health": status,
        "release": identity(release) if release else None,
        "rollback": identity(previous) if previous else None,
        "reference_origin": "weak",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "drift", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--deployment", type=Path)
    args = parser.parse_args()
    result = summary(
        json.loads(args.selection.read_bytes()),
        json.loads(args.drift.read_bytes()),
        json.loads(args.deployment.read_bytes()) if args.deployment else None,
    )
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
