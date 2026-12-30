"""Fixture-only GPT adapter. No external provider route is configured."""

from __future__ import annotations

import hashlib
import math
import threading
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any, Literal, Protocol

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


@dataclass(frozen=True)
class FixtureAuthorization:
    """Explicit test-only authorization. This never grants a live provider route."""

    model_id: str
    revision: str
    authorization_ref: str
    processing_ref: str
    max_requests: int
    max_input_tokens: int
    max_output_tokens: int

    def validate(self) -> None:
        if not all(isinstance(s, str) and s.strip() for s in (
            self.model_id, self.revision, self.authorization_ref, self.processing_ref
        )):
            raise ValueError("fixture authorization references required")
        if any(type(n) is not int or n < 1 for n in (
            self.max_requests, self.max_input_tokens, self.max_output_tokens
        )):
            raise ValueError("positive fixture limits required")


@dataclass(frozen=True)
class GPTRequest:
    model_id: str
    revision: str
    messages: tuple[dict[str, str], ...]
    seed: int
    max_output_tokens: int


class AuthorizedFixtureRoute(Protocol):
    """Injected in-process test route. No HTTP client or credentials are provided."""

    fixture_only: Literal[True]

    def count_input_tokens(self, request: GPTRequest) -> int: ...

    def complete(self, request: GPTRequest) -> FixtureReply: ...


class GPTAuthorizedFixtureProvider:
    """Exercise conditional route checks with a synthetic transport only."""

    def __init__(
        self, config: ModelConfig, authorization: FixtureAuthorization,
        route: AuthorizedFixtureRoute,
    ):
        authorization.validate()
        if getattr(route, "fixture_only", False) is not True:
            raise GPTUnavailable("only an injected fixture route is supported")
        limit = config.decoding.get("max_output_tokens")
        if (
            config.base_model != authorization.model_id
            or config.revision != authorization.revision
            or config.adapter is not None
            or config.prompt != "{source}"
            or set(config.decoding) != {"max_output_tokens"}
            or type(limit) is not int
            or not 1 <= limit <= authorization.max_output_tokens
        ):
            raise ValueError("fixture route configuration differs from authorization")
        self.config = config
        self.authorization = authorization
        self.route = route
        self.limit = limit
        self.calls = 0
        self.lock = threading.Lock()
        self.events: list[dict[str, Any]] = []

    def __call__(self, prompt: str, config: ModelConfig, /) -> str:
        if config != self.config:
            raise ValueError("fixture configuration mismatch")
        source = model_text(prompt)
        request = GPTRequest(
            config.base_model, config.revision, tuple(messages(source)),
            config.seed, self.limit,
        )
        count = self.route.count_input_tokens(request)
        if type(count) is not int or not 0 <= count <= self.authorization.max_input_tokens:
            raise ValueError("fixture input token limit exceeded")
        with self.lock:
            if self.calls >= self.authorization.max_requests:
                raise GPTUnavailable("fixture request limit exhausted")
            self.calls += 1
        event: dict[str, Any] = {"status": "error", "input_token_estimate": count}
        try:
            reply = self.route.complete(request)
            event.update(input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
                         latency_ms=reply.latency_ms)
            if (reply.input_tokens > self.authorization.max_input_tokens
                    or reply.output_tokens > self.limit):
                raise GPTProviderError("fixture usage exceeds configured limits")
            if reply.error == "timeout":
                event["status"] = "timeout"
                raise TimeoutError("fixture timeout")
            if reply.error or not reply.text.strip():
                raise GPTProviderError("fixture provider error")
            output = model_text(reply.text)
            event["status"] = "ok"
            return output
        finally:
            with self.lock:
                self.events.append(event)

    def metadata(self) -> dict[str, Any]:
        return {
            "run_kind": "fixture", "live_route": False, "model_id": self.config.base_model,
            "revision": self.config.revision, "seed": self.config.seed,
            "decoding": self.config.decoding, "usage_and_latency": "fixture supplied",
            "authorization": asdict(self.authorization),
        }
