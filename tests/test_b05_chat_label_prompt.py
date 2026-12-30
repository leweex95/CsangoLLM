"""Synthetic-only tests for the external label boundary."""

import json
from typing import Any

import pytest

from csango_llm.data.processing.chat_label_prompt import (
    ChatLabelProvider,
    build_prompt,
    parse_label_response,
)


def test_prompt_contains_only_quoted_clean_input():
    text = 'Minta "mondat".'
    prompt = build_prompt(text)
    assert prompt.endswith(json.dumps(text, ensure_ascii=False))
    with pytest.raises(ValueError):
        build_prompt("  ")


@pytest.mark.parametrize(
    "raw",
    [
        '```json\n{"hu":"x","ambiguous":false,"notes":""}\n```',
        '{"hu":"x","hu":"y","ambiguous":false,"notes":""}',
        '{"hu":"x","ambiguous":0,"notes":""}',
        '{"hu":"","ambiguous":false,"notes":""}',
        '{"hu":"x","ambiguous":true,"notes":""}',
        '{"hu":"x","ambiguous":false,"notes":"","extra":1}',
        '[]',
    ],
)
def test_rejects_invalid_json_labels(raw):
    with pytest.raises(ValueError):
        parse_label_response(raw)


def test_permission_is_required_before_callable():
    calls = []
    provider = ChatLabelProvider(lambda prompt: calls.append(prompt) or "")
    cases: tuple[dict[str, Any], ...] = (
        {},
        {"allow_external_processing": True},
        {"allow_external_processing": True, "source_external_processing_approved": True},
        {"allow_external_processing": True, "source_external_processing_approved": True,
         "source_rights_evidence": "  "},
    )
    for options in cases:
        with pytest.raises(PermissionError):
            provider.translate("Minta.", **options)
    assert calls == []


def test_injected_callable_receives_no_rights_reference():
    calls = []

    def ask(prompt):
        calls.append(prompt)
        return '{"hu":" Minta. ","ambiguous":false,"notes":" ok "}'

    label = ChatLabelProvider(ask).translate(
        "Minta.", allow_external_processing=True, source_external_processing_approved=True,
        source_rights_evidence="private-registry-ref",
    )
    assert label == {"hu": "Minta.", "ambiguous": False, "notes": "ok"}
    assert calls == [build_prompt("Minta.")]
    assert "private-registry-ref" not in calls[0]


def test_uncertainty_remains_explicit():
    assert parse_label_response('{"hu":"","ambiguous":true,"notes":"unclear"}')["ambiguous"]


def test_provider_failure_does_not_expose_exception():
    def ask(_):
        raise RuntimeError("sensitive response")

    with pytest.raises(RuntimeError, match="external label provider failed"):
        ChatLabelProvider(ask).translate(
            "Minta.", allow_external_processing=True, source_external_processing_approved=True,
            source_rights_evidence="test-ref",
        )


@pytest.mark.parametrize("text", ["[név]", "Minta[", "Minta]"])
def test_brackets_block_external_processing(text):
    calls = []
    provider = ChatLabelProvider(lambda prompt: calls.append(prompt) or "")
    with pytest.raises(ValueError, match="bracketed"):
        provider.translate(
            text, allow_external_processing=True, source_external_processing_approved=True,
            source_rights_evidence="test-ref",
        )
    assert calls == []
