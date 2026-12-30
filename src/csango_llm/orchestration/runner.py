"""Plan or run private QLoRA candidates on a trusted local GPU host."""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from csango_llm.training.research_data import load

MODELS = {
    "qwen17": ("Qwen/Qwen3-1.7B", "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"),
    "qwen4": ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554"),
}
DEFAULT_MODELS = ("qwen17",)
PRESETS = {
    "small": DEFAULT_MODELS,
    "standard": ("qwen17", "qwen4"),
    "comparison": ("qwen17", "qwen4"),
}
WORKFLOW = ".github/workflows/continuous-training-request.yml"


def configurations(preset: str) -> list[dict]:
    if preset.startswith("models:"):
        requested = preset.removeprefix("models:").split(",")
        if not requested or any(m not in MODELS for m in requested):
            raise ValueError("unknown model")
        names = tuple(dict.fromkeys((*DEFAULT_MODELS, *requested)))
    elif preset in PRESETS:
        names = PRESETS[preset]
    else:
        raise ValueError("unknown preset")
    return [
        {
            "name": name,
            "config": {
                "model_id": MODELS[name][0],
                "revision": MODELS[name][1],
                "max_steps": 100,
                "save_steps": 25,
            },
        }
        for name in names
    ]


def plan(snapshot: Path, preset: str, decision: Path | None = None) -> dict:
    _, _, data = load(snapshot / "manifest.json")
    if decision:
        receipt = json.loads(decision.read_bytes())
        if receipt["new_train_sha256"] != data["split_sha256"]["train"]:
            raise ValueError("drift decision belongs to another snapshot")
        if receipt.get("retrain") is not True:
            return {"run": False, "reason": "no_drift_trigger", "candidates": []}
    return {"run": True, "dataset": data, "candidates": configurations(preset)}


def github_request(run: dict, approved_head: str, actor: str) -> str:
    if (
        run.get("event") != "workflow_dispatch"
        or run.get("conclusion") != "success"
        or run.get("head_branch") != "master"
        or run.get("head_sha") != approved_head
        or run.get("actor", {}).get("login") != actor
        or run.get("path", "").split("@")[0] != WORKFLOW
    ):
        raise ValueError("untrusted workflow request")
    kaggle = re.fullmatch(r"csango-training-kaggle-([a-z0-9,]+)", run.get("display_title", ""))
    if kaggle:
        preset = "models:" + kaggle[1]
        configurations(preset)
        return "kaggle:" + preset
    custom = re.fullmatch(r"csango-training-models-([a-z0-9,]+)", run.get("display_title", ""))
    if custom:
        preset = "models:" + custom[1]
        configurations(preset)
        return preset
    match = re.fullmatch(
        r"csango-training-request-(small|standard|comparison)", run.get("display_title", "")
    )
    if not match:
        raise ValueError("invalid workflow preset")
    return match[1]


def fetch_runs() -> list[dict]:
    url = (
        "https://api.github.com/repos/leweex95/CsangoLLM/actions/workflows/"
        "continuous-training-request.yml/runs?event=workflow_dispatch&status=success&per_page=30"
    )
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "csango-local-runner"}
    if os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
        return json.load(resp)["workflow_runs"]


def execute(snapshot: Path, output: Path, planned: dict, devices: list[int]) -> None:
    import torch  # pyright: ignore[reportMissingImports]

    if not planned["run"]:
        return
    if (
        not devices
        or len(set(devices)) != len(devices)
        or any(d < 0 or d >= torch.cuda.device_count() for d in devices)
    ):
        raise ValueError("distinct available CUDA devices required")
    output.mkdir(parents=True, exist_ok=False)
    (output / "plan.json").write_text(json.dumps(planned, indent=2), encoding="utf-8")
    visible = os.environ.get("CUDA_VISIBLE_DEVICES")
    physical = visible.split(",") if visible else None

    def run_slot(slot: int) -> list[dict]:
        results = []
        device = devices[slot]
        for candidate in planned["candidates"][slot :: len(devices)]:
            name = candidate["name"]
            config = output / (name + "-config.json")
            config.write_text(json.dumps(candidate["config"]), encoding="utf-8")
            env = os.environ.copy()
            env.update(
                {
                    "CUDA_VISIBLE_DEVICES": physical[device] if physical else str(device),
                    "HF_HUB_OFFLINE": "1",
                    "HF_HUB_DISABLE_TELEMETRY": "1",
                    "TRANSFORMERS_OFFLINE": "1",
                    "WANDB_DISABLED": "true",
                }
            )
            command = [
                sys.executable,
                "-m",
                "csango_llm.training.research_qlora",
                "--mode",
                "research",
                "--manifest",
                str(snapshot / "manifest.json"),
                "--schema",
                "contracts/sentence_pair.schema.json",
                "--config",
                str(config),
                "--output",
                str(output / name),
            ]
            with (output / (name + ".log")).open("xb") as log:
                status = subprocess.run(
                    command, env=env, stdout=log, stderr=log, check=False
                ).returncode
            results.append({"candidate": name, "exit_code": status})
        return results

    with ThreadPoolExecutor(max_workers=len(devices)) as pool:
        results = [r for batch in pool.map(run_slot, range(len(devices))) for r in batch]
    (output / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    if any(r["exit_code"] for r in results):
        raise RuntimeError("one or more training candidates failed; inspect private logs")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=PRESETS, default="small")
    parser.add_argument("--models", help="Comma-separated model keys; defaults are always included")
    parser.add_argument("--preview", action="store_true", help="show public configuration only")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--decision", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--devices", default="0")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--github-run", type=int)
    parser.add_argument("--approved-head")
    parser.add_argument("--actor")
    args = parser.parse_args()
    chosen = "models:" + args.models if args.models else args.preset
    if args.preview:
        print(json.dumps(configurations(chosen)))
        return
    if not args.snapshot or not args.output:
        parser.error("--snapshot and --output required")
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(root) or not args.snapshot.resolve().is_relative_to(
        root
    ):
        parser.error("snapshot and output must be under private research storage")
    preset = chosen
    if args.github_run:
        if (
            not args.approved_head
            or not re.fullmatch(r"[a-f0-9]{40}", args.approved_head)
            or not args.actor
        ):
            parser.error("approved head and actor required for GitHub requests")
        run = next((r for r in fetch_runs() if r["id"] == args.github_run), None)
        if not run:
            parser.error("successful request not found in recent workflow runs")
        preset = github_request(run, args.approved_head, args.actor)
    planned = plan(args.snapshot, preset, args.decision)
    if args.execute:
        execute(args.snapshot, args.output, planned, [int(d) for d in args.devices.split(",")])
    else:
        print(json.dumps({"run": planned["run"], "candidates": planned["candidates"]}))


if __name__ == "__main__":
    main()
