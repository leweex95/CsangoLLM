"""Self-authored D06 screening fixtures. No corpus text."""

import pytest

from csango_llm.augmentation.quality import QualityConfig, screen


def fixture():
    rights = {
        action: {"value": "allowed", "evidence": "fixture permission",
                 "evidence_date": "2026-01-01"}
        for action in (
            "collect", "store", "train", "evaluate", "external_process", "distribute_data",
            "distribute_derivatives", "distribute_weights",
        )
    }
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    row = {
        "id": "a", "schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
        "lineage": ["p"], "rights_ref": "r", "language": None, "dialect": None,
        "settlement": None, "provenance_type": "synthetic", "document_group": None,
        "speaker_group": None, "quality_status": "unreviewed", "hu": "A gép működik.",
        "cs_raw": "A masina jár.", "cs_text": "A masina jár.", "target_origin": "synthetic",
        "source_origin": "synthetic", "split": "train", "confidence": "medium",
        "normalization_version": "v1", "generation_method": "substitution",
        "parent_ids": ["p"], "generator_version": "v1", "modern_concept_ids": ["c"],
    }
    concept = {
        "id": "lex", "schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
        "lineage": ["p"], "rights_ref": "r", "language": None, "dialect": None,
        "settlement": None, "provenance_type": "proposed", "document_group": None,
        "speaker_group": None, "quality_status": "accepted",
        "forms": [{"hu": "gép", "cs": "masina"}], "lemma": "gép", "gloss": "device",
        "evidence_ids": ["p"], "concept_id": "c", "status": "attested",
    }
    return row, {"assignments": [{"id": "p", "split": "train"}, {"id": "t", "split": "test"}],
                 "ancestry": {}, "registry": registry, "concepts": {"c": concept},
                 "collision_check": lambda _: [], "domains": {"c": "work"}}


def test_accept_and_balance():
    row, context = fixture()
    report = screen([row], **context)
    assert report["counts"] == {"accept": 1, "review": 0, "reject": 0}
    assert report["accepted_domain_counts"] == {"work": 1}
    assert report["acceptance_rate"] == 1


@pytest.mark.parametrize("parent", ["t", "missing"])
def test_held_out_and_unknown_ancestry(parent):
    row, context = fixture()
    row["parent_ids"] = [parent]
    assert "unsafe_ancestry" in screen([row], **context)["decisions"][0]["reasons"]


def test_nested_ancestry_and_cycle():
    row, context = fixture()
    row["parent_ids"] = ["child"]
    context["ancestry"] = {"child": ["t"]}
    assert screen([row], **context)["counts"]["reject"] == 1
    context["ancestry"] = {"child": ["child"]}
    assert screen([row], **context)["counts"]["reject"] == 1


def test_rights_and_collision_fail_closed():
    row, context = fixture()
    context["registry"]["r"]["rights"]["train"]["value"] = "unknown"
    assert "rights_unverified" in screen([row], **context)["decisions"][0]["reasons"]
    row, context = fixture()
    context["collision_check"] = lambda _: ["collision"]
    assert "held_out_collision" in screen([row], **context)["decisions"][0]["reasons"]
    context["collision_check"] = None
    assert screen([row], **context)["counts"]["review"] == 1


def test_schema_and_concept():
    row, context = fixture()
    row["target_origin"] = "attested"
    assert "schema" in screen([row], **context)["decisions"][0]["reasons"]
    row, context = fixture()
    context["concepts"]["c"]["status"] = "unknown"
    assert "concept_unapproved" in screen([row], **context)["decisions"][0]["reasons"]


def test_duplicate_and_review_flags():
    row, context = fixture()
    duplicate = row | {"id": "b"}
    report = screen([row, duplicate], **context)
    assert "duplicate" in report["decisions"][1]["reasons"]
    row["cs_text"] = "A gép működik."
    assert "source_target_identical" in screen([row], **context)["decisions"][0]["reasons"]


def test_caps_and_proposed():
    row, context = fixture()
    other = row | {"id": "b", "hu": "A gép dolgozik.", "cs_text": "Masina dolgozik."}
    report = screen([row, other], **context, config=QualityConfig(max_parent=1))
    assert "parent_cap" in report["decisions"][1]["reasons"]
    context["concepts"]["c"]["status"] = "proposed"
    assert "proposed_vocabulary" in screen([row], **context)["decisions"][0]["reasons"]


def test_invalid_config():
    with pytest.raises(ValueError):
        QualityConfig(near_threshold=0)

def test_cli_report(tmp_path):
    import json
    import subprocess
    import sys

    row, context = fixture()
    del context["collision_check"]
    context["collision_reasons"] = {"a": []}
    rows = tmp_path / "rows.jsonl"
    ctx = tmp_path / "context.json"
    output = tmp_path / "report.json"
    rows.write_text(json.dumps(row) + chr(10), encoding="utf-8")
    ctx.write_text(json.dumps(context), encoding="utf-8")
    subprocess.run(
        [sys.executable, "-m", "csango_llm.augmentation.quality",
         str(rows), str(ctx), str(output)], check=True,
    )
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["counts"]["accept"] == 1
