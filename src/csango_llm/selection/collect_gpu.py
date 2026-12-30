"""Collect private validation predictions from an H03 GPU adapter."""

import argparse
import json
import os
from pathlib import Path

from csango_llm.selection.gpu_inference import GpuInference
from csango_llm.selection.promotion import collect


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "snapshot", "protocol", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if any(
        not p.resolve().is_relative_to(root)
        for p in (args.run, args.snapshot, args.protocol, args.output)
    ):
        parser.error("all inputs and outputs must be in private research storage")
    protocol = json.loads(args.protocol.read_bytes())
    model = GpuInference(args.run)
    envelope = collect(args.snapshot, model.identity, protocol, model)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    main()
