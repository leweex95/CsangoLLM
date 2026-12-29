"""Local deployment adapter for a separately running llama.cpp server."""

import argparse
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NOTICE = "Research output. Dialect authenticity and proposed terminology are unverified."


def make_handler(upstream, model_id, version, origin):
    slot = threading.Lock()

    def request_backend(path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            upstream.rstrip("/") + path, data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as response:
            return json.load(response)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Never log submitted text or request URLs.

        def send_json(self, status, value):
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if self.headers.get("Origin") == origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.end_headers()
            self.wfile.write(body)

        def error(self, status, code, message, retryable=False):
            self.send_json(status, dict(code=code, message=message, retryable=retryable))

        def allowed(self):
            supplied = self.headers.get("Origin")
            if supplied and supplied != origin:
                self.error(403, "origin", "Origin is not allowed.")
                return False
            return True

        def do_OPTIONS(self):
            if not self.allowed():
                return
            self.send_response(204)
            if self.headers.get("Origin") == origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self):
            if not self.allowed():
                return
            if self.path != "/health":
                self.error(404, "not_found", "Route not found.")
                return
            try:
                state = request_backend("/health")
                ready = state.get("status") == "ok"
            except (OSError, ValueError, AttributeError):
                ready = False
            self.send_json(200 if ready else 503, {
                "status": "ok" if ready else "degraded",
                "model_id": model_id if ready else None,
                "model_version": version if ready else None,
            })

        def do_POST(self):
            if not self.allowed():
                return
            if self.path != "/translate":
                self.error(404, "not_found", "Route not found.")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 32000:
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict) or set(data) - {"text", "model"}:
                    raise ValueError
                text = data.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > 5000:
                    raise ValueError
                if data.get("model") not in (None, model_id):
                    raise ValueError
            except (ValueError, UnicodeError):
                self.error(400, "invalid_request", "Invalid text or model.")
                return
            if not slot.acquire(blocking=False):
                self.error(503, "busy", "Inference is busy.", True)
                return
            started = time.monotonic()
            try:
                result = request_backend("/v1/chat/completions", {
                    "messages": [
                        {"role": "system", "content": (
                            "Translate standard Hungarian into Northern Csángó. "
                            "Return only the translation.")},
                        {"role": "user", "content": text},
                    ], "temperature": 0, "max_tokens": 256, "stream": False,
                    "chat_template_kwargs": {"enable_thinking": False},
                })
                translation = result["choices"][0]["message"]["content"].strip()
                if not translation:
                    raise ValueError
            except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
                self.error(503, "backend_unavailable", "Inference unavailable.", True)
                return
            finally:
                slot.release()
            self.send_json(200, dict(translation=translation, model_id=model_id,
                                     model_version=version, notice=NOTICE,
                                     latency_ms=round((time.monotonic() - started) * 1000)))

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--upstream", default="http://127.0.0.1:8081")
    parser.add_argument("--origin", default="http://localhost:8080")
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--version", required=True, help="Actual local model revision or checksum")
    args = parser.parse_args()
    handler = make_handler(args.upstream, args.model_id, args.version, args.origin)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"Listening on http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
