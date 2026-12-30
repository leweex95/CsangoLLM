"""Synthetic-only tests for the blocked GPT baseline route."""

import hashlib
import json
from dataclasses import replace
from typing import Literal

import pytest

from csango_llm.evaluation.providers.gpt import (
    FixtureAuthorization,
    FixtureReply,
    GPTAuthorizedFixtureProvider,
    GPTFixtureProvider,
    GPTProviderError,
    GPTRequest,
    GPTUnavailable,
    estimate_budget,
    require_live_route,
)
from csango_llm.evaluation.runner import ModelConfig, evaluate
from csango_llm.training.qlora import messages


def config() -> ModelConfig:
    return ModelConfig("fixture-gpt", "fixture-v1", None, "{source}", {}, 42)


def test_fixture_uses_shared_instruction_and_records_usage() -> None:
    provider = GPTFixtureProvider(config(), {
        "MOCK source": FixtureReply("MOCK target", 3, 2, 4.5, response="fixture response"),
    })
    assert provider("MOCK source", config()) == "MOCK target"
    event = provider.events[0]
    assert event["fixture_response"]["input_tokens"] == 3
    assert event["fixture_response"]["latency_ms"] == 4.5
    assert event["fixture_response"]["response"] == "fixture response"
    assert messages("MOCK source")[0]["content"].endswith("Return only the translation.")
    assert provider.metadata()["live_route"] is False
    with pytest.raises(GPTUnavailable):
        require_live_route()


def test_failure_and_configuration_boundaries() -> None:
    provider = GPTFixtureProvider(config(), {"timeout": FixtureReply("", error="timeout")})
    with pytest.raises(TimeoutError):
        provider("timeout", config())
    with pytest.raises(GPTProviderError):
        provider("missing", config())
    with pytest.raises(ValueError):
        provider("timeout", ModelConfig("other", "fixture-v1", None, "{source}", {}, 42))
    with pytest.raises(ValueError):
        GPTFixtureProvider(ModelConfig("fixture", "v1", None, "{reference}", {}, 42), {})
    with pytest.raises(ValueError):
        FixtureReply("", output_tokens=-1)


def test_budget_uses_explicit_caps_and_prices() -> None:
    assert estimate_budget(3, 100, 20)["estimated_max_cost"] is None
    budget = estimate_budget(3, 100, 20, input_price_per_million=2,
                             output_price_per_million=4)
    assert budget == {"requests": 3, "input_token_cap": 300, "output_token_cap": 60,
                      "estimated_max_cost": 0.00084}
    with pytest.raises(ValueError):
        estimate_budget(1, -1, 5)
    with pytest.raises(ValueError):
        estimate_budget(1, 1, 1, input_price_per_million=float("nan"))


def test_e02_keeps_fixture_failures_in_denominator(tmp_path) -> None:
    rows = [
        {"id": "a", "group_id": "g1", "split": "validation", "hu": "first", "cs_text": "one"},
        {"id": "b", "group_id": "g2", "split": "validation", "hu": "second", "cs_text": "two"},
    ]
    data = ("\n".join(json.dumps(row) for row in rows) + "\n").encode()
    (tmp_path / "validation.jsonl").write_bytes(data)
    manifest = {"dataset_version": "fixture", "validation": {
        "file": "validation.jsonl", "count": 2, "sha256": hashlib.sha256(data).hexdigest(),
    }}
    provider = GPTFixtureProvider(config(), {"first": FixtureReply("one"),
                                              "second": FixtureReply("", error="timeout")})
    report = evaluate(tmp_path, manifest, config(), provider)
    assert report["failures"] == 1
    assert report["records"][1]["failure"] == "timeout"
    assert report["summary"]["metrics"][0]["denominator"] == 2


class SyntheticRoute:
    fixture_only: Literal[True] = True

    def __init__(self) -> None:
        self.requests: list[GPTRequest] = []

    def count_input_tokens(self, request: GPTRequest) -> int:
        return len(request.messages[-1]["content"].split())

    def complete(self, request: GPTRequest) -> FixtureReply:
        self.requests.append(request)
        return FixtureReply("fixture output", 1, 2, 3.0)


def fixture_authorization() -> FixtureAuthorization:
    return FixtureAuthorization("fixture-gpt", "fixture-v1", "fixture-grant",
                                "fixture-processing", 1, 3, 4)


def fixture_config() -> ModelConfig:
    return ModelConfig("fixture-gpt", "fixture-v1", None, "{source}",
                       {"max_output_tokens": 4}, 42)


def test_injected_route_is_bound_and_limited() -> None:
    route = SyntheticRoute()
    provider = GPTAuthorizedFixtureProvider(fixture_config(), fixture_authorization(), route)
    assert provider("fixture source", fixture_config()) == "fixture output"
    request = route.requests[0]
    assert request.messages == tuple(messages("fixture source"))
    assert request.max_output_tokens == 4
    assert provider.events[0]["status"] == "ok"
    assert "fixture source" not in repr(provider.events)
    assert provider.metadata()["live_route"] is False
    with pytest.raises(GPTUnavailable):
        provider("another source", fixture_config())
    assert len(route.requests) == 1


def test_injected_route_rejects_mismatches_before_completion() -> None:
    route = SyntheticRoute()
    auth = fixture_authorization()
    with pytest.raises(ValueError):
        GPTAuthorizedFixtureProvider(fixture_config(), replace(auth, processing_ref=""), route)
    with pytest.raises(ValueError):
        GPTAuthorizedFixtureProvider(fixture_config(), replace(auth, model_id="other"), route)
    provider = GPTAuthorizedFixtureProvider(fixture_config(), auth, route)
    with pytest.raises(ValueError):
        provider("one two three four", fixture_config())
    with pytest.raises(ValueError):
        provider("source", replace(fixture_config(), revision="different"))
    assert not route.requests
    with pytest.raises(GPTUnavailable):
        require_live_route()


def test_injected_route_retains_failed_request_budget() -> None:
    class TimeoutRoute(SyntheticRoute):
        def complete(self, request: GPTRequest) -> FixtureReply:
            self.requests.append(request)
            return FixtureReply("", 1, 0, 5.0, error="timeout")

    route = TimeoutRoute()
    provider = GPTAuthorizedFixtureProvider(fixture_config(), fixture_authorization(), route)
    with pytest.raises(TimeoutError):
        provider("source", fixture_config())
    assert provider.events[0]["status"] == "timeout"
    with pytest.raises(GPTUnavailable):
        provider("source", fixture_config())
    assert len(route.requests) == 1
