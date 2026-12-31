import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from csango_llm.data.releases.official import release_dataset

PROJECT = Path(__file__).resolve().parents[1]


def test_local_console_release_end_to_end(tmp_path):
    private = tmp_path / "CsangoLLM" / "private-data"
    private.mkdir(parents=True)
    rows = [
        {"id": str(i), "split": split, "source": "source " + str(i)}
        for i, split in enumerate(("train", "validation", "test"))
    ]
    assignments = [{"id": r["id"], "split": r["split"], "group_id": r["id"]} for r in rows]
    frozen = {r["id"]: r for r in assignments}
    payload = {
        "schema_version": 1,
        "release_version": "v1.0.0",
        "lexicon": rows,
        "entries": {
            r["id"]: {"status": "reviewed", "translation": "translation " + r["id"], "tags": []}
            for r in rows
        },
        "counts": dict.fromkeys(("train", "validation", "test"), 1),
    }
    releases = private / "releases"
    release_dataset(payload, frozen, set(), releases)
    assignment_path = private / "assignments.jsonl"
    assignment_path.write_text("".join(json.dumps(r) + "\n" for r in assignments), encoding="utf-8")
    quarantine = private / "quarantine.json"
    quarantine.write_text(
        json.dumps(
            {
                "excluded_ids": [],
                "assignment_sha256": hashlib.sha256(assignment_path.read_bytes()).hexdigest(),
            }
        ),
        encoding="utf-8",
    )
    config = private / "config.json"
    config.write_text(
        json.dumps(
            {
                "snapshot": str(releases / "v1.0.0"),
                "root": str(private / "operations"),
                "assignments": str(assignment_path),
                "quarantine": str(quarantine),
                "releases": str(releases),
            }
        ),
        encoding="utf-8",
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    env = os.environ | {"LOCALAPPDATA": str(tmp_path), "PYTHONPATH": str(PROJECT / "src")}
    process = subprocess.Popen(
        [
            sys.executable,
            str(PROJECT / "deploy/console.py"),
            "--site",
            str(tmp_path),
            "--config",
            str(config),
            "--port",
            str(port),
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    def request(path, body=None, headers=None):
        req = urllib.request.Request(
            origin + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers=headers or {},
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.load(response)

    try:
        for _ in range(100):
            try:
                token = request("/api/session")["token"]
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError("console did not start")
        public = "https://leweex95.github.io"

        def bridge_request(path, method="GET", extra=None, body=None):
            req = urllib.request.Request(
                origin + path, method=method,
                headers={"Origin": public} | (extra or {}),
                data=json.dumps(body).encode() if body is not None else None,
            )
            return urllib.request.urlopen(req, timeout=5)

        with bridge_request("/api/health") as response:
            assert response.headers["Access-Control-Allow-Origin"] == public
        for path, extra in (
            ("/api/session", {"X-Console-Token": token}),
            ("/api/status", {}),
            ("/api/status", {"Origin": "https://example.com", "X-Console-Token": token}),
            ("/api/status", {"Host": "example.com", "X-Console-Token": token}),
        ):
            try:
                bridge_request(path, extra=extra)
            except urllib.error.HTTPError as error:
                assert error.code == 403
                if path == "/api/session":
                    assert error.headers.get("Access-Control-Allow-Origin") is None
            else:
                raise AssertionError("unpaired or untrusted request accepted")
        with bridge_request("/api/status", extra={"X-Console-Token": token}) as response:
            assert json.load(response)["snapshot_version"] == "v1.0.0"
        with bridge_request("/api/datasets/assignments", "OPTIONS", {
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type, x-console-token",
            "Access-Control-Request-Private-Network": "true",
        }) as response:
            assert response.status == 204
            assert response.headers["Access-Control-Allow-Private-Network"] == "true"
        with bridge_request("/api/datasets/assignments", "POST", {
            "Content-Type": "application/json", "X-Console-Token": token,
        }, {"ids": ["1"]}) as response:
            assert json.load(response) == {"1": "validation"}
        try:
            bridge_request("/api/datasets/assignments", "OPTIONS", {
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization",
            })
        except urllib.error.HTTPError as error:
            assert error.code == 403
        else:
            raise AssertionError("unapproved preflight header accepted")
        status = request("/api/status")
        assert status["snapshot_counts"] == payload["counts"]
        assert status["snapshot_version"] == "v1.0.0"
        assert status["frozen_source_allocation"] == payload["counts"]
        assert status["current_official"] and not status["configured"]
        headers = {"Content-Type": "application/json", "Origin": origin, "X-Console-Token": token}
        assert request("/api/datasets/assignments", {"ids": ["1"]}, headers) == {"1": "validation"}
        try:
            request("/api/datasets/release", payload, headers | {"Origin": "https://example.com"})
        except urllib.error.HTTPError as error:
            assert error.code == 403
        else:
            raise AssertionError("cross-origin release accepted")
        result = request("/api/datasets/release", payload | {"release_version": "v1.1.0"}, headers)
        assert result["counts"] == payload["counts"]
        assert request("/api/status")["current_official"]
    finally:
        process.terminate()
        process.wait(timeout=10)
