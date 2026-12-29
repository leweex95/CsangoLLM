"""Measure a real local llama-server process on Windows using self-authored prompts."""

import argparse
import ctypes
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROMPTS = ["Ma a könyvtárba megyek.", "A vonat pénteken három órakor indul.",
           "Kérem, hozza magával a füzetét az órára."]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def get_json(url, payload=None, timeout=180):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def peak_working_set(process):
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in (
                "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                "PagefileUsage", "PeakPagefileUsage")]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    api = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    api.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    api.restype = wintypes.BOOL
    if not api(wintypes.HANDLE(int(process._handle)), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.PeakWorkingSetSize


def stream_sample(base, text):
    payload = {"messages": [
        {"role": "system", "content": "Translate standard Hungarian into Northern Csángó. "
         "Return only the translation."}, {"role": "user", "content": text}],
        "temperature": 0, "max_tokens": 64, "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(base + "/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    first = None
    timings = None
    count = None
    with urllib.request.urlopen(request, timeout=180) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            data = line[6:].strip()
            if data == b"[DONE]":
                break
            chunk = json.loads(data)
            for choice in chunk.get("choices", []):
                if choice.get("delta", {}).get("content") and first is None:
                    first = time.perf_counter() - start
            if chunk.get("usage"):
                count = chunk["usage"].get("completion_tokens")
            if chunk.get("timings"):
                timings = chunk["timings"]
    elapsed = time.perf_counter() - start
    if first is None:
        raise RuntimeError("No streamed content received")
    speed = ((count - 1) / (elapsed - first)
             if count and count > 1 and elapsed > first else None)
    return {"ttft_seconds": round(first, 4), "elapsed_seconds": round(elapsed, 4),
            "completion_tokens": count,
            "stream_tokens_per_second": round(speed, 2) if speed else None,
            "server_timings": timings}


def wait_ready(process, url, seconds=180):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError(f"Process exited with code {process.returncode}")
        try:
            get_json(url, timeout=1)
            return
        except (OSError, ValueError):
            time.sleep(0.1)
    raise TimeoutError("Health check did not become ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    import hashlib
    with args.model.open("rb") as file:
        actual = hashlib.file_digest(file, "sha256").hexdigest()
    if actual.lower() != args.sha256.lower():
        raise ValueError("Model checksum mismatch")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    port, adapter_port = free_port(), free_port()
    base = f"http://127.0.0.1:{port}"
    adapter = f"http://127.0.0.1:{adapter_port}"
    processes = []
    log_path = args.output.with_suffix(".log")
    with log_path.open("wb") as log:
        try:
            start = time.perf_counter()
            server = subprocess.Popen([str(args.server.resolve()), "-m", str(args.model.resolve()),
                "--host", "127.0.0.1", "--port", str(port), "-c", "2048", "-np", "1", "-ngl", "0"],
                stdout=log, stderr=subprocess.STDOUT)
            processes.append(server)
            wait_ready(server, base + "/health")
            startup = time.perf_counter() - start
            samples = [stream_sample(base, prompt) for prompt in PROMPTS]
            bridge = subprocess.Popen([sys.executable, str(Path(__file__).with_name("serve.py")),
                "--port", str(adapter_port), "--upstream", base, "--model-id", args.model_id,
                "--version", actual], stdout=log, stderr=subprocess.STDOUT)
            processes.append(bridge)
            wait_ready(bridge, adapter + "/health")
            health = get_json(adapter + "/health")
            response = get_json(adapter + "/translate", {"text": PROMPTS[0]})
            if not response.get("translation") or response.get("model_version") != actual:
                raise RuntimeError("Invalid real adapter response")
            report = {"model_id": args.model_id, "sha256": actual, "context": 2048,
                      "gpu_layers": 0, "startup_seconds": round(startup, 4),
                      "peak_working_set_bytes": peak_working_set(server), "samples": samples,
                      "adapter_health": health["status"], "adapter_translation_ok": True,
                      "adapter_latency_ms": response["latency_ms"]}
            args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == "__main__":
    main()
