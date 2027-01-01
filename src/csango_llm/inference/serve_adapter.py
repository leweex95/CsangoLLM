"""Serve a verified local PEFT adapter through the loopback inference API."""

import argparse
from pathlib import Path

from csango_llm.api.server import create_server
from csango_llm.api.service import Service
from csango_llm.inference.real import RealProvider, RuntimeConfig


def build_service(config: RuntimeConfig, timeout: float = 120) -> Service:
    """Load the selected adapter before exposing the service."""
    if not config.adapter_dir or not config.adapter_files:
        raise ValueError("A local adapter and its complete checksum inventory are required")
    if timeout <= 0:
        raise ValueError("Timeout must be positive")
    provider = RealProvider(config)
    provider.warmup()
    return Service(provider, production=True, timeout=timeout, concurrency=1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="Private runtime manifest")
    parser.add_argument("--selection", type=Path,
                        default=Path("docs/models/base_model_manifest.json"))
    parser.add_argument("--model-slot", choices=("primary", "fallback"), default="primary")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--origin", action="append", default=[], help="Allowed browser origin")
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    config = RuntimeConfig.from_manifest(args.manifest, args.selection, args.model_slot)
    service = build_service(config, args.timeout)
    try:
        server = create_server(("127.0.0.1", args.port), service, origins=tuple(args.origin))
        try:
            print(f"Adapter API listening on http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        service.close()


if __name__ == "__main__":
    main()
