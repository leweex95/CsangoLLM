"""Loopback-only research console and private dataset release control."""

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import uuid
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from csango_llm.data.releases.annotated import FingerprintRequired, release_annotations
from csango_llm.data.releases.official import release_dataset
from csango_llm.deployment import atlas_local, diagnostics, lexical_matcher
from csango_llm.deployment.local import atomic
from csango_llm.deployment.release_summary import summary
from csango_llm.drift.decision import decide
from csango_llm.git_revision import approved_head
from csango_llm.orchestration.runner import configurations, fetch_runs, github_request, plan

PUBLIC_ORIGIN = "https://leweex95.github.io"
BRIDGE_HEADERS = {"content-type", "x-console-token"}
BRIDGE_GET = {
    "/api/health", "/api/status", "/api/prelabels", "/api/atlas", "/api/profile",
    "/api/lexical-matcher",
    "/lab/monitor/continuous.json",
}
BRIDGE_POST = {
    "/translate", "/api/atlas/save", "/api/lexical-matcher/save",
    "/api/training-settings", "/api/train",
    "/api/datasets/assignments", "/api/datasets/release",
    "/api/datasets/release-annotations",
}


def bridge_origin(headers, port: int) -> str | None:
    """Classify requests after validating the loopback Host and browser origin."""
    host = headers.get("Host", "")
    if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
        return None
    origin = headers.get("Origin")
    if origin == PUBLIC_ORIGIN:
        return "public"
    if origin == "http://" + host:
        return "local"
    if origin is None and headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"):
        return "local"
    return None


def paired(headers, token: str) -> bool:
    supplied = headers.get("X-Console-Token", "")
    return supplied.isascii() and secrets.compare_digest(supplied, token)


def valid_preflight(headers, port: int) -> bool:
    requested = {h.strip().lower() for h in headers.get(
        "Access-Control-Request-Headers", ""
    ).split(",") if h.strip()}
    return (bridge_origin(headers, port) == "public"
            and headers.get("Access-Control-Request-Method") in ("GET", "POST")
            and requested <= BRIDGE_HEADERS)


def private_config(path: Path | None) -> dict:
    if path is None:
        return {}
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not path.resolve().is_relative_to(root):
        raise ValueError("configuration must be private")
    config = json.loads(path.read_bytes())
    for key in ("snapshot", "root", "assignments", "quarantine", "protocol", "policy", "releases",
                "champion_envelope"):
        if key in config and not Path(config[key]).resolve().is_relative_to(root):
            raise ValueError("configuration paths must be private")
    return config


class Jobs:
    def __init__(self):
        self.lock = threading.Lock()
        self.process = None
        self.ident = None

    def status(self):
        with self.lock:
            return {
                "id": self.ident,
                "running": self.process is not None and self.process.poll() is None,
                "exit_code": self.process.poll() if self.process else None,
            }

    def start(self, config: dict, models: str, project: Path, snapshot=None, drift=None,
              backend="local"):
        configurations("models:" + models)
        for key in ("snapshot", "root", "protocol", "policy"):
            if key not in config:
                raise ValueError("private pipeline configuration missing")
        selected = Path(snapshot or config["snapshot"])
        if not plan(selected, "models:" + models)["dataset"]["validation_count"]:
            raise ValueError("paired validation required")
        if backend not in ("local", "kaggle"):
            raise ValueError("unknown training backend")
        with self.lock:
            if self.process and self.process.poll() is None:
                raise ValueError("training already running")
            ident = uuid.uuid4().hex
            root = Path(config["root"])
            root.mkdir(parents=True, exist_ok=True)
            command = [
                sys.executable,
                "-m",
                "csango_llm.orchestration.pipeline",
                "--snapshot",
                str(snapshot or config["snapshot"]),
                "--output",
                str(root / ("ui-" + ident)),
                "--root",
                str(root),
                "--protocol",
                config["protocol"],
                "--policy",
                config["policy"],
                "--models",
                models,
                "--devices",
                str(config.get("devices", "0")),
            ]
            if drift:
                command.extend(["--drift", str(drift)])
            if backend == "kaggle":
                command = [sys.executable, "-m", "csango_llm.orchestration.kaggle_runner",
                           "--snapshot", str(selected), "--root", str(root), "--models", models,
                           "--policy", config["policy"]]
                if drift:
                    command.extend(["--drift", str(drift)])
                if (root / "champion.json").exists():
                    envelope = config.get("champion_envelope")
                    if envelope:
                        if not Path(envelope).is_file():
                            raise ValueError("configured champion validation envelope missing")
                        command.extend(["--champion-envelope", envelope])
            with (root / ("ui-" + ident + ".log")).open("xb") as log:
                self.process = subprocess.Popen(command, cwd=project, stdout=log, stderr=log)
            self.ident = ident
            return {"id": ident, "running": True}


def latest_snapshot(config: dict) -> Path:
    initial = Path(config["snapshot"])
    if "releases" not in config:
        return initial
    directory = Path(config["releases"])
    versions = [p.name.removesuffix(".receipt.json") for p in directory.glob("v*.receipt.json")]
    versions = [v for v in versions if re.fullmatch(r"v\d+\.\d+\.\d+", v)]
    if not versions:
        return initial
    return directory / max(versions, key=lambda v: tuple(map(int, v[1:].split("."))))


def snapshot_bytes(path: Path) -> tuple[bytes, bytes]:
    return (path / "manifest.json").read_bytes(), (path / "train.jsonl").read_bytes()


def prelabels_view(config: dict) -> dict:
    """Expose validation proposals on loopback and only aggregate test receipts."""
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    folder = Path(config["snapshot"]).resolve().parent
    if not folder.is_relative_to(private):
        raise ValueError("private storage required")
    result = {}
    for split in ("validation", "test"):
        directory = folder / (split + "-prelabels-v1")
        receipt = json.loads((directory / "receipt.json").read_bytes())
        result[split] = {key: receipt[key] for key in ("count", "nonempty", "uncertain", "status")}
        if split == "validation":
            raw = (directory / "prelabels.jsonl").read_bytes()
            if hashlib.sha256(raw).hexdigest() != receipt["sha256"]:
                raise ValueError("prelabel checksum differs")
            rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
            if len(rows) != receipt["count"] or any(r.get("split") != split for r in rows):
                raise ValueError("invalid validation proposals")
            result[split]["entries"] = [
                {key: r[key] for key in ("id", "source", "translation", "uncertain")}
                for r in rows
            ]
    return result


def training_settings(config: dict) -> dict:
    path = Path(config["root"]) / "training-settings.json"
    saved = json.loads(path.read_bytes()) if path.exists() else {}
    backend = saved.get("backend", config.get("training_backend", "local"))
    models = saved.get("models", config.get("models", "qwen17,qwen4"))
    if backend not in ("local", "kaggle"):
        raise ValueError("invalid training backend")
    models = ",".join(c["name"] for c in configurations("models:" + models))
    return {"backend": backend, "models": models}


def save_training_settings(config: dict, body: dict) -> dict:
    backend = body["backend"]
    if backend not in ("local", "kaggle"):
        raise ValueError("invalid training backend")
    models = ",".join(c["name"] for c in configurations("models:" + body["models"]))
    settings = {"backend": backend, "models": models}
    root = Path(config["root"])
    root.mkdir(parents=True, exist_ok=True)
    atomic(root / "training-settings.json", settings)
    return settings


def allocation(config: dict) -> dict | None:
    if "assignments" not in config:
        return None
    counts = Counter()
    with Path(config["assignments"]).open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                counts[json.loads(line)["split"]] += 1
    return {split: counts[split] for split in ("train", "validation", "test")}


def pending_dispatch(runs: list[dict], seen: set[int], head: str, actor: str) -> tuple | None:
    for run in sorted(runs, key=lambda r: r["id"]):
        if run["id"] in seen:
            continue
        try:
            choice = github_request(run, head, actor)
        except ValueError:
            continue
        return run["id"], choice
    return None


def continuous_receipt(config: dict) -> dict | None:
    if "root" not in config:
        return None
    root = Path(config["root"])
    results = sorted(root.glob("*/pipeline-result.json"), key=lambda p: p.stat().st_mtime)
    if not results:
        return None
    result_path = results[-1]
    result = json.loads(result_path.read_bytes())
    directory = result_path.parent
    deployment = None
    request = result.get("request", "")
    if re.fullmatch(r"[a-f0-9]{32}\.request\.json", request):
        deployment = {"status": "pending", "release": result.get("release")}
        response = root / "requests" / request.replace(".request.json", ".result.json")
        if response.exists():
            deployment = json.loads(response.read_bytes())
    selection_name = result.get("selection", "selection.json")
    if selection_name not in ("selection.json", "selection-decision.json"):
        raise ValueError("invalid selection receipt")
    trigger = result.get("trigger", "drift")
    drift = json.loads((directory / "drift.json").read_bytes()) if trigger == "drift" else None
    return summary(
        json.loads((directory / selection_name).read_bytes()),
        drift,
        deployment,
        dataset_version=result.get("dataset_version"),
        trigger=trigger,
    )


class Automation:
    """Local-only drift scheduling and MLflow mirroring."""

    def __init__(self, config: dict, jobs: Jobs, project: Path):
        self.config, self.jobs, self.project = config, jobs, project
        self.status = {
            "drift": "not configured",
            "registry": "not configured",
            "workflow": "not configured",
        }
        self.stop = threading.Event()

    def tick(self):
        config = self.config
        if not all(k in config for k in ("snapshot", "root", "protocol", "policy")):
            return
        root = Path(config["root"])
        root.mkdir(parents=True, exist_ok=True)
        current = latest_snapshot(config)
        state_path = root / "console-automation.json"
        state = json.loads(state_path.read_bytes()) if state_path.exists() else {}
        job = self.jobs.status()
        if state.get("running_job") and not job["id"]:
            # A previous console process exited before observing the job result.
            state.pop("running_job", None)
            atomic(state_path, state)
        if job["id"] and not job["running"] and job["exit_code"] == 0:
            if state.get("running_job") == job["id"]:
                state["baseline"] = state.pop("attempted")
                state.pop("running_job", None)
                atomic(state_path, state)
        if "baseline" not in state:
            state["baseline"] = str(Path(config["snapshot"]).resolve())
            atomic(state_path, state)
        previous = Path(state["baseline"])
        receipt = decide(snapshot_bytes(previous), snapshot_bytes(current))
        self.status["drift"] = "retrain recommended" if receipt["retrain"] else "stable"
        if (
            receipt["retrain"]
            and not job["running"]
            and not state.get("running_job")
            and state.get("attempted") != str(current.resolve())
        ):
            settings = training_settings(config)
            decision = root / ("drift-" + uuid.uuid4().hex + ".json")
            atomic(decision, receipt)
            started = self.jobs.start(
                config, settings["models"], self.project, current, decision,
                backend=settings["backend"]
            )
            state.update(attempted=str(current.resolve()), running_job=started["id"])
            atomic(state_path, state)
        # A failed job is not retried automatically. Manual training remains available.
        if job["id"] and not job["running"] and job["exit_code"] != 0:
            if state.get("running_job") == job["id"]:
                state.pop("running_job", None)
                atomic(state_path, state)
        actor = config.get("github_actor")
        if actor:
            try:
                head = approved_head(self.project)
                runs = fetch_runs()
                if "workflow_seen" not in state:
                    state["workflow_seen"] = [r["id"] for r in runs]
                    atomic(state_path, state)
                pending = pending_dispatch(runs, set(state["workflow_seen"]), head, actor)
                self.status["workflow"] = "listening"
                if pending:
                    ident, choice = pending
                    if self.jobs.status()["running"] or state.get("running_job"):
                        self.status["workflow"] = "waiting for current job"
                    elif not plan(current, choice.removeprefix("kaggle:"))["dataset"][
                        "validation_count"
                    ]:
                        self.status["workflow"] = "waiting for paired validation"
                    else:
                        backend = "kaggle" if choice.startswith("kaggle:") else "local"
                        preset = choice.removeprefix("kaggle:")
                        models = ",".join(c["name"] for c in configurations(preset))
                        started = self.jobs.start(
                            config, models, self.project, current, backend=backend
                        )
                        state["workflow_seen"].append(ident)
                        state.update(running_job=started["id"], attempted=str(current.resolve()))
                        atomic(state_path, state)
                        self.status["workflow"] = "training queued"
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                self.status["workflow"] = "unavailable"
        pointer = root / "champion.json"
        if pointer.exists():
            release = json.loads(pointer.read_bytes())["release"]
            python = Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/mlflow/venv/Scripts/python.exe"
            if state.get("registry_release") != release and python.exists():
                env = os.environ.copy()
                env["PYTHONPATH"] = str(self.project / "src")
                result = subprocess.run(
                    [str(python), "-m", "csango_llm.deployment.registry", "--root", str(root)],
                    cwd=self.project,
                    env=env,
                    capture_output=True,
                    timeout=180,
                    check=False,
                )
                self.status["registry"] = "synced" if result.returncode == 0 else "sync failed"
                if result.returncode == 0:
                    state["registry_release"] = release
                    atomic(state_path, state)
            elif state.get("registry_release") == release:
                self.status["registry"] = "synced"

    def run(self):
        while not self.stop.is_set():
            try:
                self.tick()
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                self.status["drift"] = "local configuration or service unavailable"
            self.stop.wait(300)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--port", type=int, default=18770)
    args = parser.parse_args()
    config = private_config(args.config)
    project = Path(__file__).resolve().parents[1]
    token = secrets.token_urlsafe(32)
    jobs = Jobs()
    automation = Automation(config, jobs, project)
    thread = threading.Thread(target=automation.run, daemon=True)
    thread.start()

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(args.site.resolve()), **kw)

        def log_message(self, *a):
            pass

        def reply(self, status, data):
            raw = json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            path = urlparse(self.path).path
            if (bridge_origin(self.headers, args.port) == "public"
                    and path in BRIDGE_GET | BRIDGE_POST):
                self.send_header("Access-Control-Allow-Origin", PUBLIC_ORIGIN)
                self.send_header("Vary", "Origin")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def trusted(self):
            return bridge_origin(self.headers, args.port) is not None

        def do_OPTIONS(self):
            path = urlparse(self.path).path
            method = self.headers.get("Access-Control-Request-Method")
            if (not valid_preflight(self.headers, args.port)
                    or not ((method == "GET" and path in BRIDGE_GET)
                            or (method == "POST" and path in BRIDGE_POST))):
                self.reply(403, {"error": "forbidden"})
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", PUBLIC_ORIGIN)
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Console-Token")
            self.send_header("Vary", "Origin, Access-Control-Request-Method, "
                             "Access-Control-Request-Headers, "
                             "Access-Control-Request-Private-Network")
            if self.headers.get("Access-Control-Request-Private-Network") == "true":
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            if not self.trusted():
                self.reply(403, {"error": "host"})
                return
            path = urlparse(self.path).path
            if bridge_origin(self.headers, args.port) == "public" and (
                path not in BRIDGE_GET
                or (path != "/api/health" and not paired(self.headers, token))
            ):
                self.reply(403, {"error": "pairing required"})
                return
            if path == "/api/session":
                self.reply(200, {"token": token})
            elif path == "/api/prelabels":
                try:
                    self.reply(200, prelabels_view(config))
                except (OSError, ValueError, KeyError):
                    self.reply(503, {"error": "private prelabels unavailable"})
            elif path == "/api/lexical-matcher":
                try:
                    self.reply(200, lexical_matcher.view(config))
                except (OSError, ValueError, KeyError):
                    self.reply(503, {"error": "private lexical snapshot unavailable"})
            elif path == "/api/atlas":
                try:
                    self.reply(200, atlas_local.view(config))
                except (OSError, ValueError, KeyError):
                    self.reply(503, {"error": "private annotation data unavailable"})
            elif path == "/api/profile":
                try:
                    self.reply(200, atlas_local.profile(config))
                except (OSError, ValueError, KeyError):
                    self.reply(503, {"error": "private profile unavailable"})
            elif path == "/api/health":
                try:
                    with urllib.request.urlopen(
                        "http://127.0.0.1:5000/health", timeout=1
                    ) as response:
                        healthy = response.status == 200
                except OSError:
                    healthy = False
                self.reply(200, {"console": True, "mlflow": healthy})
            elif path == "/lab/monitor/continuous.json":
                try:
                    self.reply(200, continuous_receipt(config))
                except (ValueError, KeyError, OSError):
                    self.reply(200, None)
            elif path == "/api/status":
                counts, official, champion, current_official = None, [], None, False
                diagnostic_versions = []
                snapshot_version = None
                if "snapshot" in config:
                    raw = (latest_snapshot(config) / "manifest.json").read_bytes()
                    manifest = json.loads(raw)
                    snapshot_version = manifest.get("version")
                    counts = {
                        s: manifest.get("counts", {}).get(s, 0)
                        for s in ("train", "validation", "test")
                    }
                    digest = hashlib.sha256(raw).hexdigest()
                    current_official = any(
                        p.get("sha256") == digest
                        for p in (
                            json.loads(f.read_bytes())
                            for f in Path(config.get("releases", "__missing__")).glob(
                                "v*.receipt.json"
                            )
                        )
                    )
                if "releases" in config:
                    official = [
                        json.loads(p.read_bytes())
                        for p in Path(config["releases"]).glob("v*.receipt.json")
                    ]
                if "root" in config and (Path(config["root"]) / "champion.json").exists():
                    champion = json.loads((Path(config["root"]) / "champion.json").read_bytes())[
                        "release"
                    ][:12]
                try:
                    with urllib.request.urlopen(
                        "http://127.0.0.1:5000/health", timeout=1
                    ) as response:
                        mlflow = response.status == 200
                except OSError:
                    mlflow = False
                if mlflow:
                    try:
                        diagnostic_versions = diagnostics.listing()
                    except (OSError, ValueError, KeyError):
                        pass
                port = int(config.get("inference_port", 18001))
                serving = "unavailable"
                if port in (18000, 18001):
                    try:
                        with urllib.request.urlopen(
                            f"http://127.0.0.1:{port}/health", timeout=1
                        ) as response:
                            serving = json.load(response).get("status", "unavailable")
                    except (OSError, ValueError):
                        pass
                self.reply(
                    200,
                    {
                        "models": [c["name"] for c in configurations("comparison")],
                        "defaults": ["qwen17"],
                        "training_settings": (
                            training_settings(config) if "root" in config else None
                        ),
                        "job": jobs.status(),
                        "snapshot_counts": counts,
                        "snapshot_version": snapshot_version,
                        "frozen_source_allocation": allocation(config),
                        "official_versions": official,
                        "current_official": current_official,
                        "mlflow": mlflow,
                        "diagnostic_versions": diagnostic_versions,
                        "serving": serving,
                        "automation": automation.status,
                        "champion": champion,
                        "configured": bool(
                            counts
                            and counts.get("validation", 0) > 0
                            and config.get("protocol")
                            and config.get("policy")
                        ),
                        "release_enabled": all(
                            k in config for k in ("assignments", "quarantine", "releases")
                        ),
                    },
                )
            else:
                super().do_GET()

        def do_POST(self):
            origin = bridge_origin(self.headers, args.port)
            same_origin = (origin == "local" and self.headers.get("Origin")
                           == "http://" + self.headers.get("Host", ""))
            remote = (origin == "public" and urlparse(self.path).path in BRIDGE_POST
                      and paired(self.headers, token))
            if not (same_origin or remote):
                self.reply(403, {"error": "forbidden"})
                return
            if self.path == "/translate" and (same_origin or remote):
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if (
                        self.headers.get_content_type() != "application/json"
                        or not 0 < size <= 25000
                    ):
                        raise ValueError("invalid input")
                    text = json.loads(self.rfile.read(size))["text"]
                    if not isinstance(text, str) or not text.strip() or len(text) > 5000:
                        raise ValueError("invalid input")
                    port = int(config.get("inference_port", 18001))
                    if port not in (18000, 18001):
                        raise ValueError("invalid local inference port")
                    request = urllib.request.Request(
                        f"http://127.0.0.1:{port}/translate",
                        data=json.dumps({"text": text}).encode(),
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(request, timeout=120) as response:
                        self.reply(200, json.load(response))
                except (ValueError, KeyError, OSError):
                    self.reply(
                        503,
                        {
                            "code": "unavailable",
                            "message": "Local model unavailable.",
                            "retryable": True,
                        },
                    )
                return
            if (
                not self.trusted()
                or not (same_origin or remote)
                or not paired(self.headers, token)
                or self.headers.get_content_type() != "application/json"
            ):
                self.reply(403, {"error": "forbidden"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 32 * 1024 * 1024:
                    raise ValueError("invalid request size")
                body = json.loads(self.rfile.read(size))
                if self.path == "/api/lexical-matcher/save":
                    result = lexical_matcher.save(config, body)
                elif self.path == "/api/atlas/save":
                    result = atlas_local.save(config, body["changes"])
                elif self.path == "/api/training-settings":
                    result = save_training_settings(config, body)
                elif self.path == "/api/train":
                    result = jobs.start(config, body["models"], project, latest_snapshot(config),
                                        backend=body.get("backend", "local"))
                elif self.path == "/api/datasets/assignments":
                    ids = body["ids"]
                    if (
                        not isinstance(ids, list)
                        or len(ids) > 10000
                        or any(not isinstance(i, str) for i in ids)
                    ):
                        raise ValueError("invalid identifiers")
                    wanted = set(ids)
                    result = {}
                    for line in (
                        Path(config["assignments"]).read_text(encoding="utf-8").splitlines()
                    ):
                        if line.strip():
                            row = json.loads(line)
                            if row["id"] in wanted:
                                result[row["id"]] = row["split"]
                elif self.path == "/api/datasets/release":
                    assignment_bytes = Path(config["assignments"]).read_bytes()
                    assignments = [
                        json.loads(line)
                        for line in assignment_bytes.decode("utf-8").splitlines()
                        if line.strip()
                    ]
                    frozen = {r["id"]: r for r in assignments}
                    quarantine = json.loads(Path(config["quarantine"]).read_bytes())
                    if (
                        len(frozen) != len(assignments)
                        or quarantine.get("assignment_sha256")
                        != hashlib.sha256(assignment_bytes).hexdigest()
                    ):
                        raise ValueError("quarantine does not match frozen assignments")
                    result = release_dataset(
                        body, frozen, set(quarantine["excluded_ids"]), Path(config["releases"])
                    )
                elif self.path == "/api/datasets/release-annotations":
                    result = release_annotations(config, body["version"])
                else:
                    self.reply(404, {"error": "unknown route"})
                    return
                self.reply(200, result)
            except FingerprintRequired:
                self.reply(400, {"error": "Changed translations need a sealed fingerprint index."})
            except (ValueError, KeyError, OSError, TypeError):
                self.reply(
                    400,
                    {"error": "Check local configuration, frozen splits and version."},
                )

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Console listening on http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        automation.stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
