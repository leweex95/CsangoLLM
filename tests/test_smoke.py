"""Check the package foundation without external resources."""

import csango_llm


def test_package_import() -> None:
    assert csango_llm.__name__ == "csango_llm"