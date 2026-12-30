import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


def test_serving_restarts_after_termination(tmp_path):
    root = tmp_path / "CsangoLLM" / "private-data" / "operations"
    env = os.environ | {"LOCALAPPDATA": str(tmp_path), "PYTHONPATH": str(PROJECT / "src")}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [
        sys.executable,
        "-m",
        "csango_llm.deployment.serve",
        "--root",
        str(root),
        "serve",
        "--port",
        str(port),
    ]
    for _ in range(2):
        process = subprocess.Popen(
            command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        try:
            for _ in range(100):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                        assert b"degraded" in r.read()
                    break
                except OSError as exc:
                    if process.poll() is not None:
                        raise AssertionError("serving process exited") from exc
                    time.sleep(0.1)
            else:
                raise AssertionError("serving process did not start")
            duplicate = subprocess.run(command, env=env, capture_output=True, timeout=10)
            assert duplicate.returncode != 0
        finally:
            process.terminate()
            process.wait(timeout=10)
