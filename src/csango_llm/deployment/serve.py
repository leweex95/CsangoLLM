"""Serve a private local champion and process local promotion requests."""

import argparse
import json
import os
import threading
import uuid
from pathlib import Path

from csango_llm.api.server import create_server
from csango_llm.api.service import Service
from csango_llm.deployment.local import Champion, atomic, package


def private_root(path: Path) -> Path:
    allowed = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    root = path.resolve()
    if not root.is_relative_to(allowed):
        raise ValueError("deployment must remain in private research storage")
    return root


def process(root: Path, champion: Champion) -> None:
    queue = root / "requests"
    queue.mkdir(exist_ok=True)
    for path in sorted(queue.glob("*.request.json")):
        try:
            request = json.loads(path.read_bytes())
            if request["action"] == "activate":
                result = champion.activate(request["release"])
            elif request["action"] == "rollback":
                result = champion.rollback()
            else:
                raise ValueError("unknown action")
        except Exception:
            result = {"status": "failed", "release": champion.release}
        atomic(path.with_name(path.name.replace(".request.json", ".result.json")), result)
        path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=18001)
    promote = commands.add_parser("promote")
    promote.add_argument("--run", required=True, type=Path)
    promote.add_argument("--decision", type=Path)
    promote.add_argument("--bootstrap", action="store_true")
    commands.add_parser("rollback")
    args = parser.parse_args()
    root = private_root(args.root)
    root.mkdir(parents=True, exist_ok=True)
    queue = root / "requests"
    queue.mkdir(exist_ok=True)
    if args.action != "serve":
        request = {"action": args.action}
        if args.action == "promote":
            request = {
                "action": "activate",
                "release": package(root, args.run, args.decision, bootstrap=args.bootstrap),
            }
        path = queue / (uuid.uuid4().hex + ".request.json")
        atomic(path, request)
        print("Request queued", path.name.split(".")[0])
        return
    lock = root / "server.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    stop = threading.Event()
    try:
        champion = Champion(root)
        service = Service(champion, timeout=120)
        server = create_server(("127.0.0.1", args.port), service)

        def watch() -> None:
            while not stop.wait(1):
                process(root, champion)

        thread = threading.Thread(target=watch, daemon=True)
        thread.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            thread.join()
            server.server_close()
            service.close()
    finally:
        lock.unlink()


if __name__ == "__main__":
    main()
