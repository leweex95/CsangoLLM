import json
import threading
import urllib.error
import urllib.request

import pytest

from contracts.validate import check
from csango_llm.api.server import create_server
from csango_llm.api.service import Service
from csango_llm.inference.mock import MockProvider


def test_contract_and_errors():
    service = Service(MockProvider(), production=False, max_chars=10)
    try:
        status, health = service.health()
        assert status == 200 and not check("health", health)
        status, result = service.translate({"text": "Szia"})
        assert status == 200 and not check("translate_response", result)
        assert result["model_id"] == "mock-fixture"
        for request in ({}, {"text": " "}, {"text": "x" * 11},
                        {"text": "a\u0301"}, {"text": "x", "extra": 1},
                        {"text": "x", "model": "other"}):
            status, result = service.translate(request)
            assert status == 400 and not check("error", result)
    finally:
        service.close()
    with pytest.raises(ValueError):
        Service(MockProvider())
    unavailable = Service(None)
    try:
        assert unavailable.health()[1]["status"] == "degraded"
        assert unavailable.translate({"text": "Szia"})[0] == 503
    finally:
        unavailable.close()


def test_timeout_retains_slot_until_provider_finishes():
    done = threading.Event()

    class Slow(MockProvider):
        def translate(self, text, model=None):
            done.wait(5)
            return "fixture"

    service = Service(Slow(), production=False, timeout=0.01)
    try:
        status, result = service.translate({"text": "Szia"})
        assert status == 504 and not check("error", result)
        assert service.translate({"text": "Szia"})[1]["code"] == "busy"
    finally:
        done.set()
        service.close()


def test_default_text_boundary():
    service = Service(MockProvider(), production=False)
    try:
        assert service.translate({"text": "é" * 5000})[0] == 200
        assert service.translate({"text": "é" * 5001})[0] == 400
    finally:
        service.close()


def test_http_mock_and_cors():
    service = Service(MockProvider(), production=False)
    server = create_server(("127.0.0.1", 0), service, origins=("http://localhost:3000",))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(url + "/health", timeout=5) as response:
            assert not check("health", json.load(response))
        request = urllib.request.Request(
            url + "/translate", data=json.dumps({"text": "Szia"}).encode(),
            headers={"Content-Type": "application/json", "Origin": "http://localhost:3000"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
            assert not check("translate_response", json.load(response))
        bad = urllib.request.Request(url + "/translate", data=b"{", headers={
            "Content-Type": "application/json",
        })
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad, timeout=5)
        assert exc.value.code == 400 and not check("error", json.load(exc.value))
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        service.close()
