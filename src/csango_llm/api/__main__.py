"""Start the local inference API."""

import argparse

from csango_llm.api.server import create_server
from csango_llm.api.service import Service
from csango_llm.inference.mock import MockProvider


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mock", action="store_true", help="enable development fixture provider")
    parser.add_argument("--origin", action="append", default=[], help="allowed browser origin")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--concurrency", type=int, default=1)
    args = parser.parse_args()
    service = Service(MockProvider() if args.mock else None, production=not args.mock,
                      timeout=args.timeout, concurrency=args.concurrency)
    server = create_server((args.host, args.port), service, origins=tuple(args.origin))
    try:
        print(f"Listening on http://{args.host}:{server.server_port}")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()


if __name__ == "__main__":
    main()
