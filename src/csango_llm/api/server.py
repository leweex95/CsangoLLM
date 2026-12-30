"""Local HTTP transport for the inference service."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

from csango_llm.api.service import Response, Service, error


def create_server(address: tuple[str, int], service: Service, *,
                  origins: tuple[str, ...] = ()) -> ThreadingHTTPServer:
    if "*" in origins:
        raise ValueError("configure explicit CORS origins")

    class Handler(BaseHTTPRequestHandler):
        def setup(self) -> None:
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, format: str, *args: Any) -> None:
            # Request paths and contents can contain private text.
            pass

        def respond(self, response: Response) -> None:
            status, body = response
            payload = json.dumps(body, ensure_ascii=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            origin = self.headers.get("Origin")
            if origin is not None and origin in origins:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            if urlsplit(self.path).path == "/health":
                self.respond(service.health())
            else:
                self.respond(error(404, "not_found", "Endpoint not found."))

        def do_OPTIONS(self) -> None:
            origin = self.headers.get("Origin")
            if urlsplit(self.path).path != "/translate" or origin is None or origin not in origins:
                self.respond(error(403, "cors_denied", "Origin is not allowed."))
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Vary", "Origin")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_POST(self) -> None:
            if urlsplit(self.path).path != "/translate":
                self.respond(error(404, "not_found", "Endpoint not found."))
                return
            origin = self.headers.get("Origin")
            if origin is not None and origin not in origins:
                self.respond(error(403, "cors_denied", "Origin is not allowed."))
                return
            if self.headers.get_content_type() != "application/json":
                self.respond(error(415, "invalid_request", "Expected application/json."))
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self.respond(error(411, "invalid_request", "Content-Length is required."))
                return
            if not 0 < length <= 65536:
                self.respond(error(413, "invalid_request", "Request body exceeds limit."))
                return
            try:
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError("incomplete body")
                body = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeError, TimeoutError):
                self.respond(error(400, "invalid_request", "Invalid JSON body."))
                return
            self.respond(service.translate(body))

    return ThreadingHTTPServer(address, Handler)
