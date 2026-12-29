"""Loopback integration tests using a synthetic upstream, never model inference."""

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from serve import make_handler


class Stub(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply({"status": "ok"})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.reply({"choices": [{"message": {"content": "fixture: " +
                     data["messages"][-1]["content"]}}]})


def start_server(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


class DeploymentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub, upstream = start_server(Stub)
        cls.adapter, cls.url = start_server(make_handler(upstream, "fixture", "test",
                                                        "http://localhost:8080"))

    @classmethod
    def tearDownClass(cls):
        for server in (cls.adapter, cls.stub):
            server.shutdown()
            server.server_close()

    def test_health(self):
        with urllib.request.urlopen(self.url + "/health") as response:
            self.assertEqual(json.load(response)["status"], "ok")

    def test_translate(self):
        request = urllib.request.Request(self.url + "/translate", data=json.dumps(
            {"text": "Szia!"}).encode(), headers={"Content-Type": "application/json",
                                                  "Origin": "http://localhost:8080"})
        with urllib.request.urlopen(request) as response:
            data = json.load(response)
            self.assertEqual(data["translation"], "fixture: Szia!")
            self.assertEqual(data["model_id"], "fixture")
            self.assertEqual(response.headers["Access-Control-Allow-Origin"], "http://localhost:8080")

    def test_invalid_input_and_origin(self):
        for payload, origin, status in [({"text": " "}, "http://localhost:8080", 400),
                                        ({"text": "Szia"}, "https://example.org", 403)]:
            request = urllib.request.Request(
                self.url + "/translate", data=json.dumps(payload).encode(),
                headers={"Origin": origin})
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request)
            self.assertEqual(error.exception.code, status)

    def test_preflight(self):
        request = urllib.request.Request(self.url + "/translate", method="OPTIONS",
                                         headers={"Origin": "http://localhost:8080"})
        with urllib.request.urlopen(request) as response:
            self.assertEqual(response.status, 204)
            self.assertEqual(response.headers["Access-Control-Allow-Origin"], "http://localhost:8080")

    def test_unavailable_backend(self):
        server, url = start_server(make_handler("http://127.0.0.1:0", "fixture", "test",
                                               "http://localhost:8080"))
        try:
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(url + "/health")
            self.assertEqual(error.exception.code, 503)
            self.assertEqual(json.load(error.exception)["status"], "degraded")
            request = urllib.request.Request(url + "/translate", data=b'{"text":"Szia"}')
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request)
            self.assertEqual(error.exception.code, 503)
            self.assertTrue(json.load(error.exception)["retryable"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
