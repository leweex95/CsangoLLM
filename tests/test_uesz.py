from pathlib import Path

from csango_llm.data.uesz import parse_entry, stratified


def test_parse_synthetic_entry() -> None:
    entry = {
        "heading": "fixture²",
        "start_page": 2,
        "end_page": 3,
        "ordinal": 4,
        "parts": ["A: 1600 k. form (Ref. 1); 1700 other (Ref. 2)",
                  "J: 1600 meaning", "■ szlovák jövevényszó.", "⌂ explanation"],
    }
    record = parse_entry(entry, "abc", "https://example.test/fixture.pdf")
    assert record["homonym_raw"] == "²"
    assert record["earliest_reported_year"] == 1600
    assert record["attestations"][0]["source_ref_raw"] == "Ref. 1"
    assert record["inferred"]["donor_language"] == "Slovak"
    assert record["page_end"] == 3


def test_missing_fields_and_cross_reference() -> None:
    entry = {"heading": "fixture", "start_page": 1, "end_page": 1,
             "ordinal": 0, "parts": ["→other"]}
    record = parse_entry(entry, "abc", "https://example.test/fixture.pdf")
    assert record["cross_reference"]
    assert record["earliest_reported_year"] is None
    assert record["inferred"]["donor_language"] is None
    assert record["cross_references_raw"] == ["other"]


def test_stratified_is_deterministic() -> None:
    entries = [{"start_page": n, "ordinal": n} for n in range(1, 101)]
    selected = stratified(entries, 30, 42)
    assert selected == stratified(entries, 30, 42)
    assert len({e["ordinal"] for e in selected}) == 30
    assert min(e["start_page"] for e in selected) < 20
    assert max(e["start_page"] for e in selected) > 80


def test_atomic_checkpoint(tmp_path: Path) -> None:
    from csango_llm.data.uesz import write_json

    path = tmp_path / "checkpoint.json"
    write_json(path, {"page": 1})
    write_json(path, {"page": 2})
    assert path.read_text(encoding="utf-8") == '{"page": 2}'
    assert not path.with_suffix(".json.tmp").exists()


def test_heading_requires_entry_marker() -> None:
    from csango_llm.data.uesz import is_entry_heading

    spans = [
        {"font": "Georgia-BoldItalic", "text": "fixture"},
        {"font": "Georgia", "text": "A: 1600 form"},
    ]
    assert is_entry_heading(spans, 0)
    spans[1]["text"] = "ordinary reference"
    assert not is_entry_heading(spans, 0)
    spans[1]["text"] = "→ target"
    assert is_entry_heading(spans, 0)


def test_parenthetical_date_is_quarantined() -> None:
    entry = {"heading": "fixture", "start_page": 1, "end_page": 1,
             "ordinal": 0, "parts": ["A: 1600 form (†1200) (Ref. 1)"]}
    record = parse_entry(entry, "abc", "https://example.test/fixture.pdf")
    assert record["attestations"][0]["year"] == 1600
    assert record["earliest_reported_year"] is None
    assert record["status"] == "quarantined"


def test_senses_and_qualified_donor() -> None:
    entry = {"heading": "fixture²", "start_page": 1, "end_page": 2,
             "ordinal": 0, "parts": [
                 "A: 1600 form (Ref. 1); 1700 other (Ref. 2)",
                 "J: 1. 1600 first 2. 1700 second",
                 "■ német (feln.) jövevényszó.", "→ target"]}
    record = parse_entry(entry, "abc", "https://example.test/fixture.pdf")
    assert [s["number"] for s in record["senses"]] == [1, 2]
    assert record["inferred"]["donor_language"] == "German"
    assert record["cross_references_raw"] == ["target"]
    assert record["earliest_reported_year"] == 1600


def test_exact_field_scoring() -> None:
    import pytest

    from csango_llm.data.uesz_audit import score

    metrics = score(["CCCCCCCC"] * 46 + ["WWWWWWWW", "MMMMMMMM", "XXXXXXXX", "NNNNNNNN"])
    assert metrics["headword"]["tp"] == 46
    assert metrics["headword"]["fp"] == 2
    assert metrics["headword"]["fn"] == 2
    assert metrics["headword"]["completeness"] == 48 / 50
    with pytest.raises(ValueError):
        score(["CCCCCCCC"] * 49)


def test_homonyms_and_cross_reference_remain_separate() -> None:
    base = {"start_page": 2, "end_page": 3, "ordinal": 0}
    first = parse_entry({**base, "heading": "fixture¹", "parts": ["→ target"]},
                        "abc", "https://example.test/fixture.pdf")
    second = parse_entry({**base, "ordinal": 1, "heading": "fixture²",
                          "parts": ["A: 1800 form (Ref. 3)"]},
                         "abc", "https://example.test/fixture.pdf")
    assert first["cross_reference"] and first["earliest_reported_year"] is None
    assert second["earliest_reported_year"] == 1800
    assert first["id"] != second["id"]
    assert (first["homonym_raw"], second["homonym_raw"]) == ("¹", "²")



def test_nested_attestation_and_qualified_dates() -> None:
    base = {"heading": "fixture", "start_page": 1, "end_page": 1, "ordinal": 0}
    record = parse_entry(
        {**base, "parts": ["A: 1600 form (Ref. 1; series); 1700 other (Ref. 2)"]},
        "abc", "https://example.test/fixture.pdf",
    )
    assert len(record["attestations"]) == 2
    assert record["attestations"][0]["source_ref_raw"] == "Ref. 1; series"
    assert record["earliest_reported_year"] == 1600
    assert record["field_confidence"]["attestations"] == "high"
    uncertain = parse_entry(
        {**base, "parts": ["A: 1600–20 form (Ref. 1); unclear annotation"]},
        "abc", "https://example.test/fixture.pdf",
    )
    assert uncertain["earliest_reported_year"] is None
    assert uncertain["status"] == "quarantined"
    assert "unparsed_attestation" in uncertain["quarantine_reasons"]


def test_numbered_senses_ignore_citation_numbers() -> None:
    record = parse_entry(
        {"heading": "fixture", "start_page": 1, "end_page": 1, "ordinal": 0,
         "parts": ["J: 1. 1600 first (Ref. 2. 1700 note) 2. 1800 second"]},
        "abc", "https://example.test/fixture.pdf",
    )
    assert [s["number"] for s in record["senses"]] == [1, 2]


def test_gate_requires_fresh_review_and_every_field() -> None:
    from csango_llm.data.uesz import VERSION, validate_gate
    from csango_llm.data.uesz_audit import FIELDS

    metrics = {field: {"precision": 0.95, "recall": 0.95} for field in FIELDS}
    gate = {
        "source_sha256": "source", "pipeline_sha256": "pipeline", "pipeline_version": VERSION,
        "validated_entries": 50, "manual_visual_review": True, "fresh_holdout_verified": True,
        "sample_sha256": "a" * 64,
        "metrics": metrics,
    }
    assert validate_gate(gate, "source", "pipeline")
    assert not validate_gate(gate | {"fresh_holdout_verified": False}, "source", "pipeline")
    assert not validate_gate(gate, "other", "pipeline")
    metrics["senses"]["recall"] = 0.949
    assert not validate_gate(gate, "source", "pipeline")
