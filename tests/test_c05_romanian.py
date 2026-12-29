from copy import deepcopy
from typing import Any

import pytest

from csango_llm.linguistics.modern.romanian import LICENSE, SOURCE, build


def fixture() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    concepts = [
        {"id": "mock-1", "lemma": "első", "sense": "mock sense", "pos": "noun",
         "domain": "computing"},
        {"id": "mock-2", "lemma": "második", "sense": "other", "pos": "noun",
         "domain": "healthcare"},
    ]
    cache = [{
        "concept_id": "mock-1", "lemma": "első", "sense": "mock sense", "pos": "noun",
        "ro": "școală", "variants": [], "source_id": SOURCE,
        "locator": "https://hu.wiktionary.org/wiki/első",
        "license_url": LICENSE, "attribution": "MOCK_ONLY",
        "method": "manual_reference_lookup", "confidence": "low",
        "checked_on": "2026-01-01", "review_note": "Artificial test data",
    }]
    return concepts, cache


def test_join_unknown_and_coverage() -> None:
    concepts, cache = fixture()
    rows, audit = build(concepts, cache)
    assert rows[0]["status"] == "reference_candidate"
    assert rows[1]["status"] == "unknown"
    assert rows[1]["ro"] is None
    assert audit["reference_candidates"] == 1
    assert audit["by_domain"]["healthcare"]["reference_candidates"] == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source_id", "unapproved"),
        ("locator", "https://example.org/wiki/word"),
        ("license_url", ""),
        ("ro", "şcoală"),
        ("confidence", "high"),
        ("sense", "changed"),
        ("method", "automatic_scrape"),
    ],
)
def test_reject_invalid_cache(field: str, value: str) -> None:
    concepts, cache = fixture()
    cache[0][field] = value
    with pytest.raises(ValueError):
        build(concepts, cache)


def test_duplicate_and_variants() -> None:
    concepts, cache = fixture()
    with pytest.raises(ValueError, match="duplicate"):
        build(concepts, cache + deepcopy(cache))
    cache[0]["variants"] = [cache[0]["ro"]]
    with pytest.raises(ValueError, match="duplicate"):
        build(concepts, cache)
