"""Build and serve an authorized local research snapshot on loopback only."""

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build import ROOT, build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Authorized normalized research JSON")
    parser.add_argument("--sha256", required=True, help="Expected input SHA-256")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--c02", action="store_true", help="Read grouped C02 JSONL")
    parser.add_argument("--research-ref", help="Authorization reference for C02 research")
    args = parser.parse_args()
    output = ROOT / "artifacts" / "language-data-local"
    if args.c02:
        from c02_adapter import load_c02

        from build import write_snapshot

        data = load_c02(args.input, args.sha256, args.research_ref)
        write_snapshot(output, data)
    else:
        build(output, args.input, args.sha256, private=True)
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(output))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Private research dashboard: http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
