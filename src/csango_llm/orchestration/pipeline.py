"""Run the private training, evaluation and local promotion pipeline."""

import argparse
import gc
import json
import os
import uuid
from pathlib import Path

from csango_llm.deployment.local import atomic, manifest, package
from csango_llm.deployment.release_summary import summary
from csango_llm.drift.decision import decide
from csango_llm.orchestration.runner import configurations, execute, plan
from csango_llm.selection.gpu_inference import BaseInference, GpuInference
from csango_llm.selection.promotion import collect, compare


def run_pipeline(
    snapshot: Path,
    output: Path,
    root: Path,
    protocol: dict,
    policy: dict,
    preset: str,
    devices: list[int],
    drift: dict | None = None,
) -> dict:
    root = root.resolve()
    if not output.resolve().is_relative_to(root):
        raise ValueError("run output must be within deployment storage")
    pointer = root / "champion.json"
    champion = (
        manifest(root, json.loads(pointer.read_bytes())["release"]) if pointer.exists() else None
    )
    planned = plan(snapshot, preset)
    if drift is not None:
        if drift.get("new_train_sha256") != planned["dataset"]["split_sha256"]["train"]:
            raise ValueError("drift decision belongs to another snapshot")
        if drift.get("retrain") is not True:
            raise ValueError("drift decision does not request training")
    if not devices:
        raise ValueError("at least one CUDA device required")
    if drift is None:
        snapshot_bytes = (
            (snapshot / "manifest.json").read_bytes(),
            (snapshot / "train.jsonl").read_bytes(),
        )
        drift = decide(snapshot_bytes, snapshot_bytes)
    planned["drift_decision"] = drift
    if planned["dataset"]["validation_count"] == 0:
        raise ValueError("paired validation required for the continuous pipeline")
    execute(snapshot, output, planned, devices)
    atomic(output / "evaluation-policy.json", {"protocol": protocol, "policy": policy})
    import torch  # pyright: ignore[reportMissingImports]

    def evaluate(path: Path) -> dict:
        model = GpuInference(path, devices[0])
        try:
            return collect(snapshot, model.identity, protocol, model)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()

    if champion:
        base = evaluate(root / champion["run"])
    else:
        default = configurations("small")[0]["config"]
        model = BaseInference(default, devices[0])
        try:
            base = collect(snapshot, model.identity, protocol, model)
        finally:
            del model
            gc.collect()
            torch.cuda.empty_cache()
    candidates = []
    runs = {}
    for candidate in planned["candidates"]:
        path = output / candidate["name"]
        envelope = evaluate(path)
        candidates.append(envelope)
        runs[envelope["model_identity"]] = path
    decision = compare(snapshot, base, candidates, policy)
    if champion is None:
        decision["baseline_kind"] = "unadapted_default"
    decision_path = output / "selection.json"
    atomic(decision_path, decision)
    atomic(output / "drift.json", drift)
    atomic(output / "stakeholder-summary.json", summary(decision, drift, None))
    result = {"decision": decision["decision"], "selection": decision_path.name}
    if decision["selected"]:
        release = package(
            root, runs[decision["selected"]], decision_path, bootstrap=champion is None
        )
        queue = root / "requests"
        queue.mkdir(exist_ok=True)
        request = queue / (uuid.uuid4().hex + ".request.json")
        atomic(request, {"action": "activate", "release": release})
        result.update({"release": release, "request": request.name})
    atomic(output / "pipeline-result.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "output", "root", "protocol", "policy"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--preset", choices=("small", "standard", "comparison"), default="small")
    parser.add_argument("--models", help="Comma-separated model keys")
    parser.add_argument("--drift", type=Path, help="Private drift decision for this snapshot")
    parser.add_argument("--devices", default="0")
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if any(
        not p.resolve().is_relative_to(private)
        for p in (
            args.snapshot,
            args.output,
            args.root,
            args.protocol,
            args.policy,
            *([args.drift] if args.drift else []),
        )
    ):
        parser.error("all paths must be within private research storage")
    run_pipeline(
        args.snapshot,
        args.output,
        args.root,
        json.loads(args.protocol.read_bytes()),
        json.loads(args.policy.read_bytes()),
        "models:" + args.models if args.models else args.preset,
        [int(d) for d in args.devices.split(",")],
        json.loads(args.drift.read_bytes()) if args.drift else None,
    )


if __name__ == "__main__":
    main()
