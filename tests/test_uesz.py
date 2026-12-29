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
