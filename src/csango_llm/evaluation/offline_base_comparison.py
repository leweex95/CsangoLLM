"""Run E01 validation comparisons with one cached, pinned base engine at a time."""

import argparse
import gc
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from csango_llm.evaluation.base_comparison import compare_bases
from csango_llm.evaluation.benchmark import digest
from csango_llm.evaluation.runner import ModelConfig


class SequentialEngines:
    """Keep at most one engine alive; loading errors invalidate the whole run."""

    def __init__(self, factory: Callable[[dict], Any]):
        self.factory = factory
        self.name: str | None = None
        self.engine: Any = None
        self.load_failed = False

    def close(self) -> None:
        self.engine = None
        self.name = None
        gc.collect()

    def model(self, name: str) -> Callable[[str, ModelConfig], str]:
        def predict(prompt: str, config: ModelConfig) -> str:
            if self.name != name:
                self.close()
                if self.load_failed:
                    raise RuntimeError("engine initialization failed")
                try:
                    engine = self.factory({"model_id": config.base_model,
                                           "revision": config.revision})
                    identity = hashlib.sha256(json.dumps(
                        ["unadapted", config.base_model, config.revision]
                    ).encode()).hexdigest()
                    if engine.identity != identity:
                        raise ValueError("engine identity differs")
                    self.engine, self.name = engine, name
                except Exception:
                    self.load_failed = True
                    raise
            return self.engine(prompt, config.decoding)

        return predict


def run_offline(directory: Path, frozen: dict, frozen_sha256: str, specification: dict,
                specification_sha256: str, factory: Callable[[dict], Any] | None = None) -> dict:
    """Compare only validation; caller supplies independently recorded checksums."""
    if factory is None:
        from csango_llm.selection.gpu_inference import BaseInference

        factory = BaseInference
    engines = SequentialEngines(factory)
    candidates = specification.get("models", [])
    if not isinstance(candidates, list) or not all(
        isinstance(c, dict) and isinstance(c.get("name"), str) for c in candidates
    ):
        raise ValueError("invalid candidate specification")
    models = {c["name"]: engines.model(c["name"]) for c in candidates}
    try:
        result = compare_bases(directory, frozen, frozen_sha256, specification,
                               specification_sha256, models)
        if engines.load_failed:
            raise RuntimeError("cached engine initialization or identity verification failed")
        return result
    finally:
        engines.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--spec-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("comparison output already exists")
    frozen = json.loads(args.manifest.read_text(encoding="utf-8"))
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    if digest(spec) != args.spec_sha256:
        raise ValueError("candidate specification checksum differs")
    result = run_offline(args.directory, frozen, args.manifest_sha256, spec, args.spec_sha256)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
