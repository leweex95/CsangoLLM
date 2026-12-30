"""Produce aggregate-only usage counts for a local research dashboard."""

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path


def summarize(snapshot: Path, run: Path, proxy: Path) -> dict:
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    data = (snapshot / "train.jsonl").read_bytes()
    report = json.loads((run / "report.json").read_text(encoding="utf-8"))
    evaluation = json.loads(proxy.read_text(encoding="utf-8"))
    sha = hashlib.sha256(data).hexdigest()
    if (manifest.get("kind") != "private_weak_research" or manifest["train_sha256"] != sha
            or report["dataset_sha256"] != sha or report["kind"] != "exploratory_cpu_lora"
            or evaluation.get("evaluation") != "synthetic_source_proxy"
            or evaluation.get("test_accessed") is not False):
        raise ValueError("inconsistent research receipts")
    rows = [json.loads(line) for line in data.splitlines() if line.strip()]
    if any(row["split"] != "train" for row in rows) or len(rows) != report["dataset_count"]:
        raise ValueError("invalid training snapshot")
    counts = {r["sample_count"] for r in evaluation["reports"]}
    if len(counts) != 1 or any(r["split"] != "validation" for r in evaluation["reports"]):
        raise ValueError("inconsistent validation receipts")
    steps = report["steps"]
    if type(steps) is not int or not 0 < steps <= len(rows):
        raise ValueError("invalid training step count")
    return {"schema_version": "1.0.0", "kind": "real",
            "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "train_available": len(rows), "train_consumed": steps,
            "validation_evaluated": counts.pop(),
            "validation_components": evaluation["validation_groups"],
            "test_evaluated": 0, "test_accessed": False, "labels": "weak",
            "evaluation": "synthetic_source_proxy"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("snapshot", "run", "proxy", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be under private research storage")
    result = summarize(args.snapshot, args.run, args.proxy)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()

