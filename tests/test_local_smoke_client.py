"""Synthetic HTTP integration for the frontend smoke tool."""

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from csango_llm.api.server import create_server
from csango_llm.api.service import Service


@pytest.mark.skipif(not shutil.which("node") or not Path("/proc/self/status").exists(),
                    reason="Node and Linux process RSS required")
def test_frontend_smoke_with_synthetic_provider(tmp_path):
    class FixtureProvider:
        is_mock = False
        model_id = "Qwen/Qwen3-1.7B"
        model_version = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e+000000000000"

        def available(self):
            return True

        def translate(self, text, model=None):
            return "Synthetic fixture"

    service = Service(FixtureProvider(), production=False)
    server = create_server(("127.0.0.1", 0), service)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        output = tmp_path / "receipt.json"
        subprocess.run(
            ["node", "deploy/smoke-local-adapter.mjs",
             f"http://127.0.0.1:{server.server_port}", str(os.getpid()),
             FixtureProvider.model_id, FixtureProvider.model_version, str(output)],
            check=True, timeout=30,
        )
        receipt = json.loads(output.read_text())
        assert receipt["failures"] == 0
        assert len(receipt["records"]) == 3
        assert all(r["result"]["translation"] == "Synthetic fixture" for r in receipt["records"])
        assert all(r["server_rss_after_bytes"] > 0 for r in receipt["records"])
    finally:
        server.shutdown()
        server.server_close()
        service.close()
        thread.join()
