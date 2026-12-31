import json
import sqlite3

import pytest

from csango_llm.linguistics.modern.romanian_bulk import (
    inventory_units,
    join,
    join_unit,
    make_index,
)


def write_rows(path, rows):
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


@pytest.fixture
def index(tmp_path):
    hu = tmp_path / "hu.jsonl"
    ro = tmp_path / "ro.jsonl"
    write_rows(
        hu,
        [
            {
                "word": "vár",
                "lang_code": "hu",
                "pos": "noun",
                "etymology_number": 1,
                "senses": [
                    {"glosses": ["castle"], "translations": [{"lang_code": "ro", "word": "castel"}]}
                ],
            },
            {
                "word": "vár",
                "lang_code": "hu",
                "pos": "verb",
                "etymology_number": 2,
                "senses": [{"glosses": ["wait"]}],
            },
            {
                "word": "vár",
                "lang_code": "hu",
                "pos": "noun",
                "translations": [{"lang_code": "ro", "word": "cetate", "sense": "fortress"}],
                "senses": [{"glosses": ["fortress"]}],
            },
        ],
    )
    write_rows(
        ro,
        [
            {
                "word": "a aștepta",
                "lang_code": "ro",
                "pos": "verb",
                "senses": [{"glosses": ["wait"]}],
            },
            {
                "word": "castel",
                "lang_code": "ro",
                "pos": "noun",
                "senses": [{"glosses": ["castle"]}],
            },
        ],
    )
    dest = tmp_path / "index.sqlite"
    make_index(hu, ro, dest)
    return dest


def test_sense_scope_and_homonyms(index):
    with sqlite3.connect(index) as db:
        unit = {"id": "u", "lemma": "vár", "pos": "verb", "sense": "unmatched"}
        result = join_unit(db, unit, {})
        assert result["status"] == "ambiguous"
        assert {c["ro"] for c in result["candidates"]} == {"a aștepta"}
        sid = result["candidates"][0]["hu_sense_id"]
        linked = join_unit(db, unit, {"u": {"hu_sense_id": sid, "review_ref": "mock-review"}})
        assert linked["status"] == "inferred"
        with pytest.raises(ValueError):
            join_unit(db, unit, {"u": {"hu_sense_id": "wrong", "review_ref": "mock"}})


def test_documented_and_unscoped(index):
    with sqlite3.connect(index) as db:
        unit = {"id": "u", "lemma": "vár", "pos": "noun", "sense": "unmatched"}
        result = join_unit(db, unit, {})
        assert any(c["method"] == "documented" for c in result["candidates"])
        sid = next(c["hu_sense_id"] for c in result["candidates"] if c["ro"] == "cetate")
        result = join_unit(db, unit, {"u": {"hu_sense_id": sid, "review_ref": "mock"}})
        assert result["status"] == "documented"


def test_bank_no_date_filter_and_missing(index, tmp_path):
    bank = tmp_path / "bank.jsonl"
    write_rows(
        bank,
        [
            {
                "id": "old",
                "headword_raw": "vár¹",
                "homonym_raw": "¹",
                "earliest_reported_year": 1200,
                "senses": [{"number": 1, "evidence_raw": "mock"}],
            },
            {"id": "new", "lemma": "hiány", "sense": "mock", "pos": "noun"},
        ],
    )
    assert inventory_units({"id": "x", "headword_raw": "vár", "senses": []})[0]["lemma"] == "vár"
    output = tmp_path / "out.jsonl"
    audit = join(index, bank, output)
    assert audit["unique_headwords"] == 2
    assert audit["missing_headwords"] == 1
    assert audit["statuses"]["missing"] == 1
    with pytest.raises(FileExistsError):
        join(index, bank, output)


def test_wikiszotar_templates():
    from csango_llm.linguistics.modern.romanian_wikiszotar import extract_text

    rows = extract_text(
        "ház",
        "{{hunfn}}\n{{-ford-}}\n{{trans-top|lakóépület}}\n"
        "*{{ro}}: {{t+|ro|casă|f}}, {{t|ro|locuință|f}}\n"
        "{{trans-bottom}}\n{{t|ro|outside}}",
        "123",
    )
    assert [r["ro"] for r in rows] == ["casă", "locuință"]
    assert rows[0]["sense_id"] == rows[1]["sense_id"]
    assert rows[0]["pos"] == "noun"


def test_incremental(index, tmp_path):
    bank = tmp_path / "bank.jsonl"
    write_rows(bank, [{"id": "a", "lemma": "vár", "sense": "wait", "pos": "verb"}])
    first = tmp_path / "first.jsonl"
    join(index, bank, first)
    write_rows(
        bank,
        [
            {"id": "a", "lemma": "vár", "sense": "wait", "pos": "verb"},
            {"id": "b", "lemma": "hiány", "sense": None, "pos": "noun"},
        ],
    )
    report = join(index, bank, tmp_path / "second.jsonl", previous=first)
    assert report["reused"] == 1
    assert report["statuses"]["missing"] == 1
