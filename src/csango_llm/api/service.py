"""Bounded provider execution and contract shaped API responses."""

from __future__ import annotations

import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from typing import Any

from csango_llm.inference.provider import Provider

Response = tuple[int, dict[str, Any]]


def error(status: int, code: str, message: str, retryable: bool = False) -> Response:
    return status, {"code": code, "message": message, "retryable": retryable}


class Service:
    def __init__(self, provider: Provider | None, *, production: bool = True,
                 timeout: float = 30, concurrency: int = 1, max_chars: int = 5000):
        if timeout <= 0 or concurrency < 1 or max_chars < 1:
            raise ValueError("invalid service limits")
        if production and provider is not None and provider.is_mock:
            raise ValueError("production requires a real provider")
        self.provider = provider
        self.timeout = timeout
        self.max_chars = max_chars
        self.slots = threading.BoundedSemaphore(concurrency)
        self.pool = ThreadPoolExecutor(max_workers=concurrency)

    def close(self) -> None:
        self.pool.shutdown(wait=False, cancel_futures=True)

    def ready(self) -> bool:
        try:
            return self.provider is not None and self.provider.available()
        except Exception:
            return False

    def health(self) -> Response:
        provider = self.provider
        return 200, {"status": "ok" if self.ready() else "degraded",
                     "model_id": provider.model_id if provider else None,
                     "model_version": provider.model_version if provider else None}

    def translate(self, body: Any) -> Response:
        if not isinstance(body, dict) or set(body) - {"text", "model"}:
            return error(400, "invalid_request", "Expected text and optional model.")
        text, model = body.get("text"), body.get("model")
        if (
            not isinstance(text, str) or not text.strip() or len(text) > self.max_chars
            or unicodedata.normalize("NFC", text) != text
            or any(0xD800 <= ord(c) <= 0xDFFF for c in text)
            or (model is not None and (
                not isinstance(model, str) or not model.strip()
                or unicodedata.normalize("NFC", model) != model
            ))
        ):
            return error(400, "invalid_request", "Invalid text or model.")
        provider = self.provider
        if provider is None or not self.ready():
            return error(503, "model_unavailable", "Model is unavailable.", True)
        if model is not None and model != provider.model_id:
            return error(400, "unknown_model", "Requested model is unavailable.")
        if not self.slots.acquire(blocking=False):
            return error(503, "busy", "Model is busy.", True)
        start = time.perf_counter()
        try:
            future = self.pool.submit(provider.translate, text, model)
        except RuntimeError:
            self.slots.release()
            return error(503, "model_unavailable", "Model is unavailable.", True)
        # A timed out call retains its slot until the provider actually finishes.
        future.add_done_callback(lambda _: self.slots.release())
        try:
            result = future.result(timeout=self.timeout)
        except TimeoutError:
            return error(504, "timeout", "Translation timed out.", True)
        except Exception:
            return error(503, "model_error", "Model could not complete translation.", True)
        if not isinstance(result, str) or not result.strip():
            return error(503, "model_error", "Model returned no translation.", True)
        return 200, {
            "translation": unicodedata.normalize("NFC", result.strip()),
            "model_id": provider.model_id, "model_version": provider.model_version,
            "latency_ms": round((time.perf_counter() - start) * 1000, 3),
            "notice": ("Mock fixture output for development only." if provider.is_mock
                       else "Experimental translation. Linguistic validation is pending."),
        }
