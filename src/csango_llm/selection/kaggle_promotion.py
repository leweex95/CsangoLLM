"""Convert private Kaggle predictions into the existing local promotion workflow."""

import argparse
import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path

from csango_llm.deployment.local import atomic, manifest, package, sha
from csango_llm.deployment.release_summary import summary
from csango_llm.orchestration.runner import MODELS
from csango_llm.selection.promotion import compare, digest
from csango_llm.training.research_data import load

PROTOCOL = {"prompt": "{source}", "decoding": {"max_new_tokens": 128, "do_sample": False}}


def _records(rows: list[dict], predictions: list[dict]) -> list[dict]:
    if not isinstance(predictions, list) or len(predictions) != len(rows):
        raise ValueError("prediction count differs from validation")
    records = []
    for row, prediction in zip(rows, predictions, strict=True):
        if (not isinstance(prediction, dict)
                or set(prediction) != {"output", "failed", "latency_ms"}):
            raise ValueError("invalid prediction fields")
        records.append({"id": row["id"], **prediction})
    return records


def promote(snapshot: Path, job: Path, root: Path, policy: dict,
            champion_envelope: dict | None = None, drift: dict | None = None) -> dict:
    """Compare locally, package only a selected candidate, and enqueue guarded activation."""
    root, job = root.resolve(), job.resolve()
    if not job.is_relative_to(root):
        raise ValueError("job must be within private deployment storage")
    train, rows, data = load(snapshot / "manifest.json")
    if not rows:
        raise ValueError("paired validation required")
    # Bind the ID-free staged rows to the same ordered local validation and training data.
    for split, expected in (("train", train), ("validation", rows)):
        path = job / "dataset" / (split + ".jsonl")
        staged = [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]
        if staged != [{"hu": r["hu"], "cs_text": r["cs_text"]} for r in expected]:
            raise ValueError("staged data differs from local snapshot")
    stage_hashes = {s: sha(job / "dataset" / (s + ".jsonl")) for s in ("train", "validation")}
    if json.loads((job / "hashes.json").read_bytes()) != stage_hashes:
        raise ValueError("staging checksum differs")
    trigger = "drift" if drift is not None else "manual"
    if drift is not None and (
        drift.get("new_train_sha256") != data["split_sha256"]["train"]
        or drift.get("new_version") != data["version"]
        or drift.get("retrain") is not True or drift.get("test_accessed") is not False
    ):
        raise ValueError("drift decision differs from the training snapshot")
    config = json.loads((job / "selection-config.json").read_bytes())
    if (config.get("schema_version") != 1
            or config.get("manifest_sha256") != data["manifest_sha256"]
            or config.get("policy_sha256") != digest(policy) or config.get("protocol") != PROTOCOL
            or config.get("trigger", "manual") != trigger
            or config.get("drift_sha256") != (digest(drift) if drift else None)):
        raise ValueError("predeclared selection configuration differs")
    pointer = root / "champion.json"
    champion = (
        manifest(root, json.loads(pointer.read_bytes())["release"]) if pointer.exists() else None
    )
    if champion and (
        champion_envelope is None
        or champion_envelope.get("model_identity") != champion["model_identity"]
        or champion_envelope.get("protocol") != PROTOCOL
    ):
        raise ValueError("current champion needs a comparable local validation envelope")
    candidates = []
    runs = {}
    baseline = champion_envelope if champion else None
    reports = sorted((job / "outputs").rglob("selection.json"))
    if not reports:
        raise ValueError("no selection receipts")
    seen = set()
    for path in reports:
        if not path.resolve().is_relative_to(job / "outputs"):
            raise ValueError("selection receipt outside job")
        receipt = json.loads(path.read_bytes())
        key = path.parent.name
        if key in seen or key not in MODELS:
            raise ValueError("unknown or duplicate candidate")
        seen.add(key)
        model_id, revision = MODELS[key]
        report_path = path.parent / "report.json"
        report = json.loads(report_path.read_bytes())
        if (
            receipt.get("schema_version") != 1
            or (receipt.get("model"), receipt.get("revision")) != (model_id, revision)
            or (report.get("model"), report.get("revision")) != (model_id, revision)
            or report.get("kind") != "private_paired_diagnostic"
            or report.get("validation_count") != len(rows)
            or receipt.get("report_sha256") != sha(report_path)
            or any(receipt.get(s + "_sha256") != stage_hashes[s] for s in stage_hashes)
        ):
            raise ValueError("candidate receipt differs from staged job")
        inventory = receipt["adapter_files"]
        adapter = path.parent / "adapter"
        if not adapter.resolve().is_relative_to(job / "outputs"):
            raise ValueError("adapter outside job")
        actual = {p.name for p in adapter.iterdir() if p.is_file()}
        if (
            not {"adapter_config.json", "adapter_model.safetensors"} <= inventory.keys()
            or actual != set(inventory)
            or any(Path(name).name != name
                   or not (adapter / name).resolve().is_relative_to(adapter.resolve())
                   or sha(adapter / name) != expected
                   for name, expected in inventory.items())
        ):
            raise ValueError("candidate adapter inventory differs")
        records = _records(rows, receipt["records"])
        if not champion and key == "qwen17":
            raw_identity = json.dumps(["unadapted", model_id, revision]).encode()
            identity = hashlib.sha256(raw_identity).hexdigest()
            baseline = {
                "model_identity": identity, "protocol": PROTOCOL,
                "manifest_sha256": data["manifest_sha256"],
                "records": _records(rows, receipt["baseline_records"]),
            }
        run = job / "selection-runs" / key
        run.mkdir(parents=True, exist_ok=False)
        shutil.copytree(adapter, run / "adapter")
        normalized = {
            "kind": "private_kaggle_candidate",
            "identity": {"config": {"model_id": model_id, "revision": revision},
                         "data": data},
            "export_sha256": inventory,
            "versions": {"backend": "kaggle", "gpu": report.get("gpu", "unknown")},
            "source_report_sha256": sha(report_path),
        }
        atomic(run / "training_report.json", normalized)
        identity = sha(run / "training_report.json")
        candidates.append({"model_identity": identity, "protocol": PROTOCOL,
                           "manifest_sha256": data["manifest_sha256"], "records": records})
        runs[identity] = run
    if seen != set(config["models"]) or len(seen) != len(config["models"]):
        raise ValueError("candidate set differs from predeclared selection")
    if baseline is None:
        raise ValueError("unadapted default baseline missing")
    decision = compare(snapshot, baseline, candidates, policy)
    if not champion:
        decision["baseline_kind"] = "unadapted_default"
    decision_path = job / "selection-decision.json"
    atomic(decision_path, decision)
    result = {"decision": decision["decision"], "selection": decision_path.name,
              "dataset_version": data["version"], "trigger": trigger}
    if decision["selected"]:
        release = package(root, runs[decision["selected"]], decision_path, bootstrap=not champion)
        queue = root / "requests"
        queue.mkdir(exist_ok=True)
        request = queue / (uuid.uuid4().hex + ".request.json")
        atomic(request, {"action": "activate", "release": release})
        result.update({"release": release, "request": request.name})
    if drift is not None:
        atomic(job / "drift.json", drift)
    atomic(job / "stakeholder-summary.json", summary(
        decision, drift, None, dataset_version=data["version"], trigger=trigger
    ))
    atomic(job / "pipeline-result.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "job", "root", "policy"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--champion-envelope", type=Path)
    parser.add_argument("--drift", type=Path)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    paths = (args.snapshot, args.job, args.root, args.policy)
    if args.champion_envelope:
        paths += (args.champion_envelope,)
    if args.drift:
        paths += (args.drift,)
    if any(not p.resolve().is_relative_to(private) for p in paths):
        parser.error("all paths must be within private research storage")
    champion = json.loads(args.champion_envelope.read_bytes()) if args.champion_envelope else None
    drift = json.loads(args.drift.read_bytes()) if args.drift else None
    print(json.dumps(promote(args.snapshot, args.job, args.root,
                             json.loads(args.policy.read_bytes()), champion, drift)))


if __name__ == "__main__":
    main()
