import pytest

from csango_llm.evaluation.providers.open_base import clean_translation
from csango_llm.training.qlora import messages


@pytest.mark.parametrize(("raw", "expected"), [
    ("  Szia!  ", "Szia!"),
    ("```text\nSzia!\n```", "Szia!"),
    ("A szöveg `jelekkel`.", "A szöveg `jelekkel`."),
])
def test_clean_translation(raw, expected):
    assert clean_translation(raw) == expected


def test_prompt_contains_no_target_in_inference():
    prompt = messages("Szia!")
    assert [item["role"] for item in prompt] == ["system", "user"]
    assert messages("Szia!", "Cél")[-1] == {"role": "assistant", "content": "Cél"}
