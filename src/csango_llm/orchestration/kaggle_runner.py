"""Run private, checksum-pinned Kaggle diagnostics from an authorized local host."""

import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from csango_llm.orchestration.runner import configurations
from csango_llm.training.research_data import load

PROJECT = Path(__file__).resolve().parents[3]
KERNEL = "leventecsibi/csangollm-private-paired-baseline"
DATASET = "leventecsibi/csangollm-private-paired-v1"


def cli(*args: str, timeout: int = 900) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "kaggle", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Kaggle command failed: " + " ".join(args[:2]))
    return result.stdout


def verify_private(root: Path) -> None:
    # Kernel list responses can omit the privacy flag. Pull saved metadata instead.
    from kaggle import api  # pyright: ignore[reportMissingImports]

    datasets = api.dataset_list(mine=True, search=DATASET.split("/")[1]) or []
    if not any(d.ref == DATASET and d.is_private is True for d in datasets):
        raise ValueError("Kaggle dataset is not verified private")
    with tempfile.TemporaryDirectory(prefix="kaggle-preflight-", dir=root) as tmp:
        cli("kernels", "pull", KERNEL, "-p", tmp, "-m")
        metadata = json.loads((Path(tmp) / "kernel-metadata.json").read_bytes())
        if metadata.get("id") != KERNEL or metadata.get("is_private") is not True:
            raise ValueError("Kaggle notebook is not verified private")


def execute(snapshot: Path, root: Path, models: str, *, policy: Path | None = None,
            champion_envelope: Path | None = None, drift: Path | None = None) -> Path:
    selected = ",".join(c["name"] for c in configurations("models:" + models))
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    snapshot, root = snapshot.resolve(), root.resolve()
    if not snapshot.is_relative_to(private) or not root.is_relative_to(private):
        raise ValueError("private storage required")
    _, _, receipt = load(snapshot / "manifest.json")
    if not receipt["validation_count"]:
        raise ValueError("paired validation required")
    if policy and not policy.resolve().is_relative_to(private):
        raise ValueError("private policy required")
    if champion_envelope and not champion_envelope.resolve().is_relative_to(private):
        raise ValueError("private champion envelope required")
    if drift and (not policy or not drift.resolve().is_relative_to(private)):
        raise ValueError("private drift receipt and selection policy required")
    drift_data = json.loads(drift.read_bytes()) if drift else None
    if drift_data is not None and (
        drift_data.get("new_train_sha256") != receipt["split_sha256"]["train"]
        or drift_data.get("new_version") != receipt["version"]
        or drift_data.get("retrain") is not True or drift_data.get("test_accessed") is not False
    ):
        raise ValueError("drift decision differs from the training snapshot")
    selection = None
    champion = None
    needs_incumbent = False
    if policy:
        from csango_llm.selection.kaggle_promotion import PROTOCOL
        from csango_llm.selection.promotion import compare, digest

        policy_data = json.loads(policy.read_bytes())
        if (root / "champion.json").exists():
            from csango_llm.deployment.local import manifest

            if champion_envelope:
                champion = json.loads(champion_envelope.read_bytes())
                release = json.loads((root / "champion.json").read_bytes())["release"]
                current = manifest(root, release)
                if (champion.get("model_identity") != current["model_identity"]
                        or champion.get("protocol") != PROTOCOL):
                    raise ValueError("champion envelope differs")
                compare(snapshot, champion, [], policy_data)
            else:
                needs_incumbent = True
        selection = {"schema_version": 1, "models": selected.split(","),
                     "manifest_sha256": receipt["manifest_sha256"],
                     "policy_sha256": digest(policy_data), "protocol": PROTOCOL,
                     "trigger": "drift" if drift_data else "manual",
                     "drift_sha256": digest(drift_data) if drift_data else None}
    root.mkdir(parents=True, exist_ok=True)
    lock = root / "kaggle-training.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    try:
        verify_private(root)
        status = cli("kernels", "status", KERNEL)
        if not any(s in status for s in ("COMPLETE", "ERROR")):
            raise RuntimeError("private Kaggle kernel is busy or unavailable")
        job = root / ("kaggle-" + uuid.uuid4().hex)
        job.mkdir()
        if needs_incumbent:
            from csango_llm.selection.incumbent import collect_cached

            champion = collect_cached(snapshot, root, job / "champion-envelope.json")
            compare(snapshot, champion, [], policy_data)
        if selection:
            (job / "selection-config.json").write_text(json.dumps(selection), encoding="utf-8")
        stage = runpy.run_path(str(PROJECT / "deploy/prepare-kaggle-paired.py"))["stage"]
        stage(snapshot, job / "dataset")
        hashes = {
            split: hashlib.sha256((job / "dataset" / (split + ".jsonl")).read_bytes()).hexdigest()
            for split in ("train", "validation")
        }
        (job / "hashes.json").write_text(json.dumps(hashes), encoding="utf-8")
        cli(
            "datasets",
            "version",
            "-p",
            str(job / "dataset"),
            "-m",
            "Private paired snapshot " + receipt["manifest_sha256"][:12],
            "--keep-tabular",
            "--quiet",
        )
        subprocess.run(
            [
                sys.executable,
                str(PROJECT / "deploy/build-kaggle-notebook.py"),
                str(job / "notebook"),
                "--models",
                selected,
                "--hashes",
                str(job / "hashes.json"),
                *(["--selection"] if selection else []),
            ],
            check=True,
            timeout=60,
        )
        pushed = cli("kernels", "push", "-p", str(job / "notebook"))
        match = re.search(r"Kernel version (\d+)", pushed)
        if not match:
            raise RuntimeError("Kaggle did not return a notebook version")
        version = KERNEL + "/" + match[1]
        deadline = time.monotonic() + 3 * 60 * 60
        while time.monotonic() < deadline:
            status = cli("kernels", "status", version)
            if "COMPLETE" in status:
                cli(
                    "kernels",
                    "output",
                    version,
                    "-p",
                    str(job / "outputs"),
                    "--quiet",
                    timeout=1800,
                )
                reports = list((job / "outputs").rglob("report.json"))
                if len(reports) != len(selected.split(",")):
                    raise RuntimeError("missing candidate reports")
                mlflow_python = private.parent / "mlflow/venv/Scripts/python.exe"
                if not mlflow_python.is_file():
                    raise RuntimeError("local MLflow environment unavailable")
                env = {
                    **os.environ,
                    "PYTHONPATH": str(PROJECT / "src"),
                    "PYTHONUTF8": "1",
                    "PYTHONIOENCODING": "utf-8",
                    "MLFLOW_DISABLE_AGENT_HINT": "1",
                }
                subprocess.run(
                    [
                        str(mlflow_python),
                        "-m",
                        "csango_llm.deployment.diagnostics",
                        str(job / "outputs"),
                    ],
                    env=env,
                    check=True,
                    timeout=600,
                )
                if policy:
                    from csango_llm.selection.kaggle_promotion import promote

                    promote(snapshot, job, root, policy_data, champion, drift_data)
                return job
            if "ERROR" in status or "CANCEL" in status:
                raise RuntimeError("Kaggle training failed")
            time.sleep(60)
        raise TimeoutError("Kaggle training exceeded the local wait limit")
    finally:
        lock.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--policy", type=Path, help="Predeclared private promotion policy")
    parser.add_argument("--champion-envelope", type=Path, help="Comparable champion validation")
    parser.add_argument("--drift", type=Path, help="Private triggering drift decision")
    args = parser.parse_args()
    job = execute(args.snapshot, args.root, args.models, policy=args.policy,
                  champion_envelope=args.champion_envelope, drift=args.drift)
    print(json.dumps({"status": "diagnostics_registered", "job": job.name}), flush=True)


if __name__ == "__main__":
    main()
