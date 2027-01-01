"""Serve a private generated atlas on loopback without copying corpus content."""
import argparse
import json
import os
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from build import snapshot

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from csango_llm.data.atlas_board import validate  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("snapshot", type=Path)
p.add_argument("--port", type=int, default=8766)
p.add_argument("--review-file", type=Path, help="Local review state in the snapshot directory")
a = p.parse_args()
private = a.snapshot.read_bytes()
private_data = json.loads(private)
board_path = a.review_file or a.snapshot.with_name(a.snapshot.stem + "-board.json")
if (board_path.resolve().parent != a.snapshot.resolve().parent
        or board_path.resolve() == a.snapshot.resolve()):
    p.error("Review file must be a separate file beside the private snapshot")
assets = {
    "/atlas.json": (private, "application/json"),
    "/atlas-mode.json": (b'{"mode":"local"}', "application/json"),
    "/snapshot.json": (json.dumps(snapshot(), ensure_ascii=False).encode(), "application/json"),
}
static_names = set()
for name in ("atlas.html", "atlas.mjs", "atlas-match.mjs", "atlas.css", "index.html",
             "style.css", "dashboard.mjs", "app.mjs", "fixture.mjs", "research-summary.json"):
    if not (HERE / name).exists():
        continue
    mime = ("text/html" if name.endswith(".html") else "text/css" if name.endswith(".css")
            else "application/json" if name.endswith(".json") else "text/javascript")
    assets["/" + name] = ((HERE / name).read_bytes(), mime)
    static_names.add("/" + name)


class Handler(BaseHTTPRequestHandler):
    def trusted(self):
        return self.headers.get("Host") in (f"127.0.0.1:{a.port}", f"localhost:{a.port}")

    def respond(self, body, mime="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.trusted():
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path == "/":
            path = "/index.html"
        if path == "/atlas-board-state":
            self.respond(board_path.read_bytes() if board_path.exists() else b"null")
            return
        if path not in assets:
            self.send_error(404)
            return
        body, mime = assets[path]
        if path in static_names:
            body = (HERE / path[1:]).read_bytes()
        self.respond(body, mime)

    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if (not self.trusted() or urlsplit(self.path).path != "/atlas-board-state"
                or origin != "http://" + self.headers.get("Host", "")
                or self.headers.get("X-Atlas-Review") != "local"
                or self.headers.get_content_type() != "application/json"):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8_000_000:
                raise ValueError("Invalid size")
            state = json.loads(self.rfile.read(size))
            validate(state, private_data)
            with tempfile.NamedTemporaryFile(dir=board_path.parent, delete=False) as out:
                temporary = out.name
                out.write(json.dumps(state, ensure_ascii=False).encode())
            os.replace(temporary, board_path)
        except (ValueError, TypeError, OSError):
            self.send_error(400)
            return
        self.respond(b'{"saved":true}')

    def log_message(self, format, *args):
        pass


with ThreadingHTTPServer(("127.0.0.1", a.port), Handler) as server:
    print(f"http://127.0.0.1:{a.port}/atlas.html", flush=True)
    server.serve_forever()
