import pytest

from csango_llm.data.kaikki_wordbank import convert
from csango_llm.data.uesz_wordbank import date_value, deduplicate, project
from csango_llm.data.uesz_wordbank_audit import gate, score
from csango_llm.data.uesz_wordbank_run import authorized


def example():
    return {"id": "test:1", "headword_raw": "próba²", "source_url": "test",
            "source_sha256": "abc", "page_start": 2, "page_end": 3,
            "attestations": [{"year": 1450, "qualifier_raw": "e."}],
            "senses": [{"number": 1, "evidence_raw": "1500 szó"}],
            "inferred": {"origin_class": "compound"}}


def test_dates_and_scope():
    row = project(example())
    assert row["headword"] == "próba"
    assert row["homonym"] == "²"
    assert row["headword_date"]["year_max"] == 1450
    assert row["headword_date"]["year_min"] is None
    assert row["senses"][0]["date"]["year"] == 1500
    assert date_value(1400, "k.")["year_min"] is None
    assert date_value(1400, "?")["status"] == "unknown"


def test_ambiguous_dates_and_conflicts():
    raw = example()
    raw["attestations"].append({"year": 1400, "qualifier_raw": "?", "ambiguous": True})
    row = project(raw)
    assert row["headword_date"]["status"] == "unknown"
    assert row["quarantine_reasons"]
    assert deduplicate([row, row]) == [row]
    with pytest.raises(ValueError):
        deduplicate([row, dict(row, headword="más")])


def test_audit_counts_missed_headings_and_wrong_dates():
    row = {"page": 1, "headword": "próba", "homonym": None, "date": date_value(1450, "")}
    wrong = dict(row, date=date_value(1451, ""))
    missing = dict(row, headword="más")
    metrics = score([wrong], [row, missing])
    assert metrics["headword"]["recall"] == 0.5
    assert metrics["date"]["fp"] == 1
    assert metrics["date"]["fn"] == 2
    assert not gate({}, "a", "b")
    assert not authorized({"source_sha256": "a", "permission_reference": "x"}, "a")


def test_kaikki_language_and_provenance():
    assert convert({"lang_code": "en", "word": "test"}, "hash") is None
    row = convert({"lang_code": "hu", "word": "próba", "pos": "noun",
                   "etymology_templates": [{"name": "bor"}], "senses": [{}]}, "hash")
    assert row is not None
    assert row["origin"] == "borrowing"
    assert row["source"]["sha256"] == "hash"
    assert row["headword_date"]["status"] == "unknown"


def test_minimal_gate_requires_fresh_review_and_both_metrics():
    report = {
        "source_sha256": "source", "pipeline_sha256": "pipeline",
        "independent_review": True, "exhaustive_pages": True, "holdout": True,
        "reviewed_pages": 10, "reviewed_entries": 50,
        "metrics": {field: {"tp": 40, "precision": 0.95, "recall": 0.95}
                    for field in ("headword", "date")},
    }
    assert gate(report, "source", "pipeline")
    assert not gate(dict(report, reviewed_entries=49), "source", "pipeline")
    assert not gate(report, "source", "other")
    report["metrics"]["date"]["recall"] = 0.94
    assert not gate(report, "source", "pipeline")
