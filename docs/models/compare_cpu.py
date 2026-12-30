"""Bounded, local-only E01 CPU comparison. No network downloads or private inputs."""

import argparse
import hashlib
import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

if __package__:
    from . import hu_eval
else:
    import hu_eval

MODELS = {
    "qwen": "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597",
    "mistral": "1270d22c0fbb3d092fb725d4d96c457b7b687a5f5a715abe1e818da303e562b6",
}
RUNTIME_SHA = "06c3bdec885e6fd711bb9fd22bedbe01ea8adbe0ccca9efe4a8294b62baa037f"
CASES_SHA = "f8c5383e43cb2c1dc3a6bdece3e09ea05f339b55831918360c48a81f746764fd"
SETTINGS = {"seed": 42, "temperature": 0.7, "top_p": 0.8, "top_k": 20,
            "max_tokens": 128, "threads": 6, "backend": "llama.cpp CPU Q4"}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(server, models):
    manifest_path = Path(__file__).with_name("e01_runtime_win64.json")
    if sha(manifest_path) != RUNTIME_SHA:
        raise ValueError("runtime manifest checksum mismatch")
    manifest = json.loads(manifest_path.read_bytes())
    if server.name != "llama-server.exe":
        raise ValueError("unexpected server name")
    actual = {p.name for p in server.parent.glob("*.dll")} | {server.name}
    if actual != set(manifest):
        raise ValueError("runtime file set mismatch")
    for name, expected in manifest.items():
        if sha(server.parent / name) != expected:
            raise ValueError("runtime checksum mismatch: " + name)
    for name, path in models.items():
        if sha(path) != MODELS[name]:
            raise ValueError("model checksum mismatch: " + name)
    cases = json.dumps(hu_eval.CASES, ensure_ascii=False, separators=(",", ":")).encode()
    if hashlib.sha256(cases).hexdigest() != CASES_SHA or len(hu_eval.CASES) != 30:
        raise ValueError("E01 cases mismatch")


def request(port, endpoint, timeout, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{endpoint}", data=body,
        headers={"Content-Type": "application/json"},
    )
    with OPENER.open(req, timeout=timeout) as response:
        return json.load(response)


def start_server(server, model, port):
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    return subprocess.Popen(
        [str(server.resolve()), "-m", str(model.resolve()), "--offline", "--host", "127.0.0.1",
         "--port", str(port), "--ctx-size", "2048", "--parallel", "1", "--threads", "6",
         "--n-gpu-layers", "0", "--jinja"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=flags,
    )


def generate(port, prompt, seed, timeout):
    start = time.monotonic()
    result = request(port, "/v1/chat/completions", timeout, {
        "messages": [{"role": "user", "content": prompt}], "seed": seed,
        "temperature": 0.7, "top_p": 0.8, "top_k": 20, "repeat_penalty": 1.0,
        "max_tokens": 128, "cache_prompt": False,
    })
    text = result["choices"][0]["message"]["content"]
    if not isinstance(text, str):
        raise ValueError("invalid model response")
    return text, round(time.monotonic() - start, 4)


def read_checkpoint(name, output):
    path = output / f"{name}.jsonl"
    done = output / f"{name}.done.json"
    rows = []
    if path.exists():
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if len(rows) > len(hu_eval.CASES):
        raise ValueError("too many checkpoint rows")
    counts = Counter()
    for i, row in enumerate(rows):
        category, prompt, patterns = hu_eval.CASES[i]
        if (row["case"] != i + 1 or row["category"] != category
                or not isinstance(row["output"], str)
                or row["passed"] != hu_eval.score_case(row["output"], patterns, category, prompt)):
            raise ValueError("invalid checkpoint row")
        counts[category] += int(row["passed"])
    if done.exists():
        record = json.loads(done.read_text(encoding="utf-8"))
        if (len(rows) != len(hu_eval.CASES) or record["sha256"] != sha(path)
                or record["model_sha256"] != MODELS[name] or record["counts"] != dict(counts)):
            raise ValueError("completed checkpoint mismatch")
    return rows, counts, done.exists()


def run_model(name, server, model, output, timeout, resume=False):
    path = output / f"{name}.jsonl"
    done = output / f"{name}.done.json"
    if not resume and (path.exists() or done.exists()):
        raise FileExistsError("model output already exists")
    rows, counts, complete = read_checkpoint(name, output)
    if complete:
        return dict(counts)
    if len(rows) == len(hu_eval.CASES):
        with done.open("x", encoding="utf-8") as stream:
            json.dump({"sha256": sha(path), "model_sha256": MODELS[name], "counts": dict(counts)},
                      stream, indent=2)
            stream.write("\n")
        return dict(counts)
    deadline = time.monotonic() + timeout
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = start_server(server, model, port)
    try:
        while True:
            if process.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError("local server failed to start before deadline")
            try:
                if request(port, "/health", min(2, max(0.1, deadline - time.monotonic()))).get(
                    "status"
                ) == "ok":
                    break
            except (OSError, ValueError, urllib.error.URLError):
                pass
            time.sleep(0.5)

        def remaining():
            seconds = deadline - time.monotonic()
            if seconds <= 0 or process.poll() is not None:
                raise TimeoutError("local model deadline or process exit")
            return min(180, seconds)

        generate(port, "Írd le ezt a szót: szép", 42, remaining())
        with path.open("a" if path.exists() else "x", encoding="utf-8") as stream:
            for i, (category, prompt, patterns) in enumerate(hu_eval.CASES):
                if i < len(rows):
                    continue
                text, seconds = generate(port, prompt, 42 + i, remaining())
                passed = hu_eval.score_case(text, patterns, category, prompt)
                counts[category] += int(passed)
                stream.write(json.dumps({"case": i + 1, "category": category, "output": text,
                                         "seconds": seconds, "passed": passed},
                                        ensure_ascii=False) + "\n")
                stream.flush()
        with done.open("x", encoding="utf-8") as stream:
            json.dump({"sha256": sha(path), "model_sha256": MODELS[name], "counts": dict(counts)},
                      stream, indent=2)
            stream.write("\n")
        return dict(counts)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--qwen", type=Path)
    parser.add_argument("--mistral", type=Path)
    parser.add_argument("--model", choices=("qwen", "mistral", "both"), default="both")
    parser.add_argument("--resume", action="store_true", help="Continue an existing verified run")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-timeout", type=int, default=1800)
    args = parser.parse_args()
    if not 60 <= args.model_timeout <= 3600:
        parser.error("model timeout must be between 60 and 3600 seconds")
    artifacts = Path(__file__).resolve().parents[2] / "artifacts"
    if not args.output.resolve().is_relative_to(artifacts) or args.output.exists() != args.resume:
        parser.error("output must be new unless --resume names an existing artifacts directory")
    models = {n: p for n, p in (("qwen", args.qwen), ("mistral", args.mistral))
              if args.model in (n, "both")}
    if any(p is None for p in models.values()):
        parser.error("provide a local path for each selected model")
    verify(args.server, models)
    config = {"model_sha256": MODELS, "runtime_sha256": RUNTIME_SHA,
              "cases_sha256": CASES_SHA, "settings": SETTINGS}
    if args.resume:
        if json.loads((args.output / "run-config.json").read_text(encoding="utf-8")) != config:
            raise ValueError("run configuration mismatch")
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        with (args.output / "run-config.json").open("x", encoding="utf-8") as stream:
            json.dump(config, stream, indent=2)
            stream.write("\n")
    scores = {}
    for name, model in models.items():
        scores[name] = run_model(
            name, args.server, model, args.output, args.model_timeout, args.resume
        )
    report = {"scope": "self-authored E01 development only", **config,
              "automatic_passes_by_category": scores, "manual_review": "pending"}
    if all((args.output / f"{name}.done.json").exists() for name in MODELS):
        report["automatic_passes_by_category"] = {
            name: dict(read_checkpoint(name, args.output)[1]) for name in MODELS
        }
        summary = args.output / "summary.json"
        if summary.exists():
            if json.loads(summary.read_text(encoding="utf-8")) != report:
                raise ValueError("summary mismatch")
        else:
            with summary.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
