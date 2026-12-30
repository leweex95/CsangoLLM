"""Collect a bounded incumbent validation envelope on the local CPU only."""

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from csango_llm.deployment.local import manifest, sha
from csango_llm.selection.kaggle_promotion import PROTOCOL
from csango_llm.selection.promotion import collect
from csango_llm.training.research_data import load

MAX_VALIDATION = 256
TIMEOUT_SECONDS = 1800


def cpu_model(run: Path) -> Any:
    import torch  # pyright: ignore[reportMissingImports]

    if torch.cuda.is_available():
        raise RuntimeError("CPU-only child process required")
    from csango_llm.selection.gpu_inference import GpuInference

    return GpuInference(run)


def build_envelope(snapshot: Path, root: Path,
                   factory: Callable[[Path], Any] = cpu_model) -> dict:
    """Verify the active release and evaluate only its frozen validation split."""
    root = root.resolve()
    pointer = root / "champion.json"
    before = pointer.read_bytes()
    release = json.loads(before)["release"]
    info = manifest(root, release)
    run = (root / info["run"]).resolve()
    if (not run.is_relative_to(root)
            or sha(run / "training_report.json") != info["model_identity"]):
        raise ValueError("incumbent release differs")
    _, rows, data = load(snapshot / "manifest.json")
    if not 1 <= len(rows) <= MAX_VALIDATION:
        raise ValueError("incumbent validation exceeds CPU bound")
    model = factory(run)
    if model.identity != info["model_identity"]:
        raise ValueError("incumbent model identity differs")
    envelope = collect(snapshot, model.identity, PROTOCOL, model)
    if (envelope["manifest_sha256"] != data["manifest_sha256"]
            or any(r["failed"] for r in envelope["records"])
            or len(envelope["records"]) != len(rows)):
        raise ValueError("incumbent validation failed or is incomplete")
    if pointer.read_bytes() != before:
        raise ValueError("champion changed during validation")
    return envelope


def collect_cached(snapshot: Path, root: Path, output: Path) -> dict:
    """Run isolated CPU inference before any external submission."""
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if any(not p.resolve().is_relative_to(private) for p in (snapshot, root, output)):
        raise ValueError("private research storage required")
    if output.exists():
        raise ValueError("incumbent envelope must be a new file")
    project = Path(__file__).resolve().parents[3]
    env = {
        **os.environ,
        "PYTHONPATH": str(project / "src"),
        "PYTHONUTF8": "1",
        "CUDA_VISIBLE_DEVICES": "",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "OMP_NUM_THREADS": "4",
        "MKL_NUM_THREADS": "4",
    }
    try:
        process = subprocess.run(
            [sys.executable, "-m", "csango_llm.selection.incumbent",
             "--snapshot", str(snapshot), "--root", str(root), "--output", str(output)],
            env=env, capture_output=True, timeout=TIMEOUT_SECONDS, check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("cached CPU incumbent evaluation timed out") from None
    if process.returncode or not output.is_file():
        raise RuntimeError("cached CPU incumbent unavailable; no Kaggle upload was started")
    return json.loads(output.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    paths = (args.snapshot, args.root, args.output)
    if any(not p.resolve().is_relative_to(private) for p in paths):
        parser.error("all paths must be within private research storage")
    envelope = build_envelope(args.snapshot, args.root)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
