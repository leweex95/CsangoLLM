"""Synthetic examples of conservative editorial-bracket handling."""

import pytest

from csango_llm.data.processing.normalize import model_text


def test_model_text_preserves_evidence_and_removes_only_verified_insertions():
    raw = "  alpha [editor note] beta [another note], gamma.  "
    assert model_text(raw, editorial_brackets=True) == "alpha beta, gamma."
    assert raw == "  alpha [editor note] beta [another note], gamma.  "
    assert model_text("a\u0301  b") == "á b"


@pytest.mark.parametrize("text", ["a [note", "a note]", "a [b [c]]", "a \\[b]",
                                  "a[b]", "[a]b", "a [b]c"])
def test_ambiguous_brackets_require_review(text):
    with pytest.raises(ValueError, match="ambiguous_brackets"):
        model_text(text, editorial_brackets=True)


def test_unknown_convention_and_empty_output_are_rejected():
    with pytest.raises(ValueError, match="unverified_brackets"):
        model_text("a [note] b")
    with pytest.raises(ValueError, match="empty_model_text"):
        model_text("[note]", editorial_brackets=True)
    with pytest.raises(ValueError, match="empty_model_text"):
        model_text("  ")
