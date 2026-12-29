"""Verify the recorded synthetic GPU smoke evidence against the current runner."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any


def source_hash(path: Path) -> str:
    # Normalize checkout line endings to the LF source used on Kaggle.
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


def verify(report: dict[str, Any], root: Path) -> None:
    identity = report["identity"]
    config = identity["config"]
    data = identity["data"]
    primary = json.loads((root / "docs/models/base_model_manifest.json").read_text(
        encoding="utf-8"
    ))["primary"]
    if identity["mode"] != "fixture" or data["purpose"] != "fixture":
        raise ValueError("smoke evidence must use synthetic fixtures")
    if (config["model_id"], config["revision"]) != (primary["model_id"], primary["revision"]):
        raise ValueError("model differs from E01 selection")
    if identity["runner_sha256"] != source_hash(root / "src/csango_llm/training/qlora.py"):
        raise ValueError("runner checksum mismatch")
    if data["schema_sha256"] != source_hash(root / "contracts/sentence_pair.schema.json"):
        raise ValueError("schema checksum mismatch")
    if not (0 < config["max_steps"] <= 2 and 0 < config["max_length"] <= 256):
        raise ValueError("smoke exceeds bounded settings")
    if not report["gpu"] or not report["cuda"] or not report["versions"]:
        raise ValueError("missing GPU environment")
    if not report["adapter_updated"] or not report["checkpoint_reloaded"]:
        raise ValueError("adapter update and reload required")
    losses = report["losses"]
    if len(losses) != config["max_steps"] or not all(math.isfinite(x) for x in losses):
        raise ValueError("finite losses required for every smoke step")
    for key in ("training_loss", "validation_loss", "elapsed_seconds",
                "peak_allocated_bytes", "peak_reserved_bytes", "inference_new_tokens"):
        if not math.isfinite(report[key]) or report[key] < 0:
            raise ValueError(f"invalid {key}")
    if not all(report[k] > 0 for k in ("elapsed_seconds", "peak_allocated_bytes",
                                        "inference_new_tokens")):
        raise ValueError("missing runtime or inference measurement")
    hashes = [identity["runner_sha256"], data["manifest_sha256"], data["schema_sha256"],
              *data["split_sha256"].values(), *report["export_sha256"].values(),
              *report["checkpoint_sha256"].values()]
    if not all(re.fullmatch(r"[a-f0-9]{64}", h) for h in hashes):
        raise ValueError("invalid evidence hash")
    if not report["export_sha256"].get("adapter_model.safetensors"):
        raise ValueError("missing adapter export hash")
    if report["checkpoint_sha256"].get("adapter_model.safetensors") != report[
        "export_sha256"
    ]["adapter_model.safetensors"]:
        raise ValueError("checkpoint and export adapter hashes differ")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    verify(json.loads(args.report.read_text(encoding="utf-8")), args.root)
    print("Synthetic smoke evidence verified against the current runner.")


if __name__ == "__main__":
    main()
