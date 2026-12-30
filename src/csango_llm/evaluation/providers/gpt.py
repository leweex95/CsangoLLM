"""Fixture-only GPT adapter. No external provider route is configured."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any

from csango_llm.data.processing.normalize import model_text
from csango_llm.evaluation.runner import ModelConfig
from csango_llm.training.qlora import messages


class GPTUnavailable(RuntimeError):
    """The owner has not supplied an authorized external GPT route."""


class GPTProviderError(RuntimeError):
    """A fixture represents a provider failure."""


def require_live_route() -> None:
    """Fail before opening any data or attempting an external request."""
    raise GPTUnavailable(
        "GPT baseline blocked: approved provider route, model ID, processing rights "
        "and budget are required"
    )


def estimate_budget(
    count: int, input_tokens_per_request: int, output_tokens_per_request: int, *,
    input_price_per_million: float | None = None,
    output_price_per_million: float | None = None,
) -> dict[str, Any]:
    """Calculate an upper token budget using caller-supplied caps and prices."""
    if any(type(n) is not int or n < 0 for n in
           (count, input_tokens_per_request, output_tokens_per_request)):
        raise ValueError("nonnegative integer counts required")
    rates = (input_price_per_million, output_price_per_million)
    if any(rate is not None and (not math.isfinite(rate) or rate < 0) for rate in rates):
        raise ValueError("invalid price")
    input_tokens = count * input_tokens_per_request
    output_tokens = count * output_tokens_per_request
    cost = None
    if input_price_per_million is not None and output_price_per_million is not None:
        cost = (input_tokens * input_price_per_million
                + output_tokens * output_price_per_million) / 1_000_000
    return {"requests": count, "input_token_cap": input_tokens,
            "output_token_cap": output_tokens, "estimated_max_cost": cost}


@dataclass(frozen=True)
class FixtureReply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0
    error: str | None = None
    response: str | None = None

    def __post_init__(self) -> None:
        if (type(self.input_tokens) is not int or type(self.output_tokens) is not int
                or min(self.input_tokens, self.output_tokens) < 0
                or not math.isfinite(self.latency_ms) or self.latency_ms < 0
                or self.error not in (None, "timeout", "provider_error")):
            raise ValueError("invalid fixture response")


class GPTFixtureProvider:
    """E02 callable using synthetic responses only, keyed by source text."""

    def __init__(self, config: ModelConfig, replies: Mapping[str, FixtureReply]):
        if not config.base_model or not config.revision or config.adapter is not None:
            raise ValueError("explicit fixture model and revision required")
        if config.prompt != "{source}":
            raise ValueError("raw source prompt required")
        self.config = config
        self.replies = dict(replies)
        self.events: list[dict[str, Any]] = []

    def __call__(self, prompt: str, config: ModelConfig, /) -> str:
        if config != self.config:
            raise ValueError("fixture configuration mismatch")
        source = model_text(prompt)
        # Match the local baseline's translation instruction. No reference is supplied.
        request = messages(source)
        reply = self.replies.get(source, FixtureReply("", error="provider_error"))
        self.events.append({
            "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "request_sha256": hashlib.sha256(
                repr(request).encode("utf-8")
            ).hexdigest(),
            "fixture_response": asdict(reply),
        })
        if reply.error == "timeout":
            raise TimeoutError("fixture timeout")
        if reply.error:
            raise GPTProviderError("fixture provider error")
        return reply.text

    def metadata(self) -> dict[str, Any]:
        return {"run_kind": "fixture", "model_id": self.config.base_model,
                "revision": self.config.revision, "seed": self.config.seed,
                "decoding": self.config.decoding, "live_route": False,
                "instruction": "shared training translation instruction",
                "latency_and_usage": "fixture supplied, not measured"}
