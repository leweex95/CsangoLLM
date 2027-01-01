"""Serve a private generated atlas on loopback without copying corpus content."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from build import snapshot

HERE = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument("snapshot", type=Path)
p.add_argument("--port", type=int, default=8766)
a = p.parse_args()
private = a.snapshot.read_bytes()
assets = {
    "/atlas.json": (private, "application/json"),
    "/snapshot.json": (json.dumps(snapshot(), ensure_ascii=False).encode(), "application/json"),
}
for name in ("atlas.html", "atlas.mjs", "atlas.css", "index.html", "style.css", "dashboard.mjs",
             "app.mjs", "fixture.mjs", "research-summary.json"):
    if not (HERE / name).exists():
        continue
    mime = ("text/html" if name.endswith(".html") else "text/css" if name.endswith(".css")
            else "application/json" if name.endswith(".json") else "text/javascript")
    assets["/" + name] = ((HERE / name).read_bytes(), mime)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            path = "/atlas.html"
        if path not in assets:
            self.send_error(404)
            return
        body, mime = assets[path]
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


with ThreadingHTTPServer(("127.0.0.1", a.port), Handler) as server:
    print(f"http://127.0.0.1:{a.port}/atlas.html", flush=True)
    server.serve_forever()
