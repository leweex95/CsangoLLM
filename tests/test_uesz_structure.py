"""Synthetic structural regressions for the etymological parser."""

from csango_llm.data.uesz import parse_entry


def parse(parts: list[str]) -> dict:
    return parse_entry(
        {"heading": "fixture", "start_page": 1, "end_page": 1, "ordinal": 0, "parts": parts},
        "fixture-hash", "https://example.test/fixture.pdf",
    )


def test_citation_labels_and_arrows_are_not_entry_fields() -> None:
    record = parse(["A: 1600 form (Ref. [J: 1700 note → false]); 1800 form (Ref. 2)",
                    "J: 1600 sense", "→ target"])
    assert len(record["attestations"]) == 2
    assert record["earliest_reported_year"] == 1600
    assert record["sense_evidence_raw"] == "1600 sense → target"
    assert record["cross_references_raw"] == ["target"]
    assert record["status"] == "extracted_unreviewed"


def test_mismatched_delimiters_quarantine_date_inference() -> None:
    record = parse(["A: 1600 form (Ref. [note)"])
    assert record["earliest_reported_year"] is None
    assert record["status"] == "quarantined"
    assert "unbalanced_field_delimiters" in record["quarantine_reasons"]


def test_negated_origin_is_not_classified_as_borrowing() -> None:
    record = parse(["■ nem német jövevényszó."])
    assert record["inferred"]["origin_class"] is None
    assert record["inferred"]["donor_language"] is None
    assert record["origin_evidence_raw"] == "nem német jövevényszó."


def test_repeated_origin_is_not_collapsed_to_one_inference() -> None:
    record = parse(["■ német jövevényszó. ■ latin jövevényszó."])
    assert record["inferred"]["origin_class"] is None
    assert record["inferred"]["donor_language"] is None
    assert "repeated_field_section" in record["quarantine_reasons"]


def test_explicit_origin_labels_remain_available() -> None:
    record = parse(["■ német (feln.) jövevényszó."])
    assert record["inferred"]["origin_class"] == "borrowing"
    assert record["inferred"]["donor_language"] == "German"
    assert parse(["■ összetett szó."])["inferred"]["origin_class"] == "compound"


def test_nested_citation_notes_preserve_form_and_source() -> None:
    record = parse(["A: 1600 fixture (Ref. 12 (note; appendix))↑; 1700 other (Ref. 13)"])
    first, second = record["attestations"]
    assert first["form_raw"] == "fixture"
    assert first["source_ref_raw"] == "Ref. 12 (note; appendix)"
    assert second["source_ref_raw"] == "Ref. 13"
    assert record["earliest_reported_year"] == 1600


def test_unclosed_citation_never_establishes_a_year() -> None:
    record = parse(["A: 1600 fixture (Ref. 12 (note)"])
    assert record["earliest_reported_year"] is None
    assert record["status"] == "quarantined"


def test_undated_prose_continuation_does_not_hide_reported_year() -> None:
    record = parse(["A: 1600 fixture (Ref. 12); további megjegyzés"])
    assert record["earliest_reported_year"] == 1600
    assert record["unparsed_attestation_evidence"] == ["további megjegyzés"]


def test_unparsed_numeric_date_remains_quarantined() -> None:
    record = parse(["A: 1600 fixture (Ref. 12); adat 1500"])
    assert record["earliest_reported_year"] is None
    assert record["status"] == "quarantined"


def test_explicit_qualified_borrowing_label() -> None:
    record = parse(["■ német eredetű jövevényszó."])
    assert record["inferred"]["origin_class"] == "borrowing"
    assert record["inferred"]["donor_language"] == "German"

