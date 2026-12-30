"""Poll private snapshots and approved GitHub dispatches on a trusted GPU host."""

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

from csango_llm.drift.decision import decide
from csango_llm.orchestration.runner import execute, fetch_runs, github_request, plan


def snapshots(root: Path) -> list[Path]:
    versions = []
    for path in root.iterdir():
        if path.is_dir() and re.fullmatch(r"v\d+\.\d+\.\d+", path.name):
            if (path / "manifest.json").is_file():
                versions.append(path)
    return sorted(versions, key=lambda p: tuple(map(int, p.name[1:].split("."))))


def write_state(path: Path, state: dict) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(temp, path)


def cycle(
    root: Path, runs: Path, state_path: Path, head: str, actor: str, devices: list[int], preset: str
) -> None:
    available = snapshots(root)
    if not available:
        return
    latest = available[-1]
    if not state_path.exists():
        write_state(
            state_path,
            {"baseline": latest.name, "requests": [r["id"] for r in fetch_runs()], "attempts": []},
        )
        return
    state = json.loads(state_path.read_text(encoding="utf-8"))
    baseline = root / state["baseline"]
    if baseline not in available:
        raise ValueError("baseline snapshot unavailable")
    requests = []
    for run in fetch_runs():
        if run["id"] in state["requests"]:
            continue
        try:
            choice = github_request(run, head, actor)
        except ValueError:
            continue
        requests.append((run["id"], choice))
    for ident, choice in reversed(requests):
        state["requests"].append(ident)
        write_state(state_path, state)  # Do not repeat a failed GPU run automatically.
        planned = plan(latest, choice)
        execute(latest, runs / ("dispatch-" + str(ident)), planned, devices)
        state["baseline"] = latest.name
        baseline = latest
        write_state(state_path, state)
    if latest != baseline and latest.name not in state["attempts"]:

        def read(path: Path) -> tuple[bytes, bytes]:
            return (path / "manifest.json").read_bytes(), (path / "train.jsonl").read_bytes()

        decision = decide(read(baseline), read(latest))
        if decision["retrain"]:
            state["attempts"].append(latest.name)
            write_state(state_path, state)
            planned = plan(latest, preset)
            planned["drift_decision"] = decision
            execute(latest, runs / ("drift-" + latest.name), planned, devices)
            state["baseline"] = latest.name
    write_state(state_path, state)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshots", "runs", "state"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--approved-head", required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--devices", default="0")
    parser.add_argument("--preset", choices=("small", "standard", "comparison"), default="small")
    parser.add_argument("--interval", type=int, default=300)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if any(
        not p.resolve().is_relative_to(private) for p in (args.snapshots, args.runs, args.state)
    ):
        parser.error("all paths must be under private research storage")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if head != args.approved_head or args.interval < 60:
        parser.error("approved clean checkout and interval >= 60 seconds required")
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        parser.error("checkout changes are not permitted")
    args.runs.mkdir(parents=True, exist_ok=True)
    devices = [int(d) for d in args.devices.split(",")]
    lock = args.state.with_suffix(args.state.suffix + ".lock")
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        while True:
            cycle(args.snapshots, args.runs, args.state, head, args.actor, devices, args.preset)
            if args.once:
                return
            time.sleep(args.interval)
    finally:
        lock.unlink()


if __name__ == "__main__":
    main()
