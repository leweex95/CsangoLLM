"""Pinned, local-only open-weight validation provider for the E02 runner."""

from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Protocol

from csango_llm.data.processing.normalize import model_text
from csango_llm.evaluation.runner import ModelConfig, scores
from csango_llm.training.qlora import Config, messages

BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
BASE_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"


def clean_translation(text: str) -> str:
    """Strip presentation whitespace and one enclosing code fence."""
    text = text.strip()
    fence = re.fullmatch("\x60\x60\x60[^\n]*\n(.*?)\n\x60\x60\x60", text, flags=re.DOTALL)
    return fence.group(1).strip() if fence else text


@dataclass(frozen=True)
class Prediction:
    text: str
    latency_ms: float
    generated_tokens: int


class Engine(Protocol):
    def predict(self, text: str) -> Prediction: ...


class _LocalEngine:
    def __init__(self, config: Config, runtime: str, max_new_tokens: int):
        import torch  # pyright: ignore[reportMissingImports]
        from transformers import (  # pyright: ignore[reportMissingImports]
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
        )

        if runtime == "nf4" and not torch.cuda.is_available():
            raise RuntimeError("NF4 requires CUDA")
        options: dict[str, Any] = {
            "revision": config.revision, "trust_remote_code": False, "local_files_only": True,
        }
        self.tokenizer = AutoTokenizer.from_pretrained(config.model_id, **options)
        if runtime == "nf4":
            options.update(
                device_map={"": 0}, torch_dtype=torch.float16,
                quantization_config=BitsAndBytesConfig(
                    load_in_4bit=True, bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16,
                ),
            )
        else:
            options["torch_dtype"] = torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(config.model_id, **options).eval()
        self.runtime = runtime
        self.max_new_tokens = max_new_tokens
        self.seed = config.seed

    def predict(self, text: str) -> Prediction:
        import torch  # pyright: ignore[reportMissingImports]

        if not text.strip():
            raise ValueError("empty input")
        inputs = self.tokenizer.apply_chat_template(
            messages(text), tokenize=True, add_generation_prompt=True,
            enable_thinking=False, return_tensors="pt",
        ).to(self.model.device)
        if inputs.shape[-1] + self.max_new_tokens > self.model.config.max_position_embeddings:
            raise ValueError("input exceeds model context")
        torch.manual_seed(self.seed)
        if self.runtime == "nf4":
            torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            output = self.model.generate(
                inputs, do_sample=False, max_new_tokens=self.max_new_tokens,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        if self.runtime == "nf4":
            torch.cuda.synchronize()
        latency = (time.perf_counter() - start) * 1000
        tokens = output[0, inputs.shape[-1]:]
        text = clean_translation(self.tokenizer.decode(tokens, skip_special_tokens=True))
        if not text:
            raise RuntimeError("empty model output")
        return Prediction(text, round(latency, 3), len(tokens))


class OpenBaseProvider:
    """E02 callable. A test engine can be injected without importing ML dependencies."""

    def __init__(self, config: Config | None = None, *, runtime: str = "cpu",
                 max_new_tokens: int = 128, engine: Engine | None = None):
        self.config = config or Config()
        self.config.validate()
        if (self.config.model_id, self.config.revision) != (BASE_MODEL, BASE_REVISION):
            raise ValueError("E01 pinned primary checkpoint required")
        if runtime not in ("cpu", "nf4") or max_new_tokens < 1:
            raise ValueError("invalid runtime or token limit")
        self.runtime = runtime
        self.max_new_tokens = max_new_tokens
        self.fixture_engine = engine is not None
        self.engine = engine or _LocalEngine(self.config, runtime, max_new_tokens)

    def predict(self, prompt: str, config: ModelConfig) -> Prediction:
        if (config.base_model, config.revision) != (BASE_MODEL, BASE_REVISION):
            raise ValueError("evaluation checkpoint mismatch")
        if config.adapter is not None or config.seed != self.config.seed:
            raise ValueError("base evaluation requires no adapter and matching seed")
        if config.prompt != "{source}":
            raise ValueError("use raw source with the shared training chat template")
        if config.decoding not in (
            {}, {"do_sample": False, "max_new_tokens": self.max_new_tokens}
        ):
            raise ValueError("decoding differs from provider configuration")
        if not prompt.strip():
            raise ValueError("empty input")
        return self.engine.predict(model_text(prompt))

    def __call__(self, prompt: str, config: ModelConfig, /) -> str:
        return self.predict(prompt, config).text

    def metadata(self) -> dict[str, Any]:
        packages: dict[str, str | None] = {}
        for package in ("torch", "transformers", "bitsandbytes", "peft"):
            try:
                packages[package] = version(package)
            except PackageNotFoundError:
                packages[package] = None
        return {
            "model_id": BASE_MODEL, "revision": BASE_REVISION, "runtime": self.runtime,
            "precision": "float32" if self.runtime == "cpu" else "nf4/float16",
            "max_new_tokens": self.max_new_tokens, "do_sample": False,
            "seed": self.config.seed, "training_config": asdict(self.config),
            "packages": packages, "local_files_only": True,
            "fixture_engine": self.fixture_engine,
            "prompt": "shared training chat template, raw source",
        }


def benchmark_validation(
    directory: Path, frozen: dict[str, Any], expected_sha256: str,
    provider: OpenBaseProvider, output: Path,
) -> dict[str, Any]:
    """Run only the predeclared base on E03's sealed validation reader.

    The report includes predictions and must be written to authorized private storage.
    Resolve E01's failed gate and verify rights before any real run.
    """
    import json

    from csango_llm.evaluation.benchmark import open_split  # pyright: ignore[reportMissingImports]

    protocol = frozen["protocol"]
    decoding = {"do_sample": False, "max_new_tokens": provider.max_new_tokens}
    if (
        protocol["base_model"] != BASE_MODEL or protocol["base_revision"] != BASE_REVISION
        or protocol["prompt"] != "{source}" or protocol["seed"] != provider.config.seed
        or protocol["decoding"] != decoding or "base" not in protocol["comparisons"]
    ):
        raise ValueError("provider differs from frozen E03 protocol")
    rows = open_split(directory, frozen, expected_sha256, "validation")
    if not rows:
        raise ValueError("empty validation split")
    for row in rows:
        model_text(row["hu"])
        model_text(row["cs_text"])
    cfg = ModelConfig(BASE_MODEL, BASE_REVISION, None, "{source}", decoding, provider.config.seed)
    records: list[dict[str, Any]] = []
    hypotheses: list[str] = []
    with output.open("x", encoding="utf-8") as stream:
        for row in rows:
            start = time.perf_counter()
            failure = None
            try:
                prediction = provider.predict(row["hu"], cfg)
                text = model_text(prediction.text)
                generated_tokens = prediction.generated_tokens
                latency = prediction.latency_ms
                if not text.strip():
                    failure = "refusal"
            except TimeoutError:
                text, generated_tokens, failure = "", 0, "timeout"
                latency = (time.perf_counter() - start) * 1000
            except Exception:
                text, generated_tokens, failure = "", 0, "model_error"
                latency = (time.perf_counter() - start) * 1000
            hypotheses.append(text)
            records.append({
                "id": row["id"], "group_id": row["group_id"], "prediction": text,
                "latency_ms": latency, "generated_tokens": generated_tokens, "failure": failure,
            })
        total_ms = sum(r["latency_ms"] for r in records)
        result = {
            "run_kind": "fixture" if provider.fixture_engine else "validation",
            "manifest_sha256": expected_sha256, "split": "validation",
            "provider": provider.metadata(), "model_config": asdict(cfg), "records": records,
            "scores": scores(hypotheses, [r["cs_text"] for r in rows]),
            "count": len(rows), "failures": sum(r["failure"] is not None for r in records),
            "mean_latency_ms": total_ms / len(rows),
            "generated_tokens_per_second": (
                sum(r["generated_tokens"] for r in records) * 1000 / total_ms
                if total_ms > 0 else None
            ),
        }
        json.dump(result, stream, ensure_ascii=False, indent=2)
    return result
