"""Synthetic tests for the modern substitution stream."""

from typing import Any

import pytest

from csango_llm.augmentation.generators.modern_substitution import generate, write_bundle
from csango_llm.augmentation.templates import digest


def fixture() -> tuple[Any, Any, Any, Any, Any]:
    rights = {action: {"value": "allowed", "evidence": "MOCK_ONLY",
                       "evidence_date": "2026-01-01"} for action in
              ("collect", "store", "train", "evaluate", "external_process", "distribute_data",
               "distribute_derivatives", "distribute_weights")}
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    base = {"schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
            "lineage": ["source"], "rights_ref": "r", "language": None, "dialect": None,
            "settlement": None, "provenance_type": "attested", "document_group": None,
            "speaker_group": None, "quality_status": "accepted"}
    parent = base | {"id": "p", "hu": "A gép működik.", "cs_raw": "fixture target",
                     "cs_text": "fixture target", "target_origin": "attested",
                     "source_origin": "synthetic", "split": "train", "confidence": "medium",
                     "normalization_version": "v1"}
    concept = base | {"id": "lex", "concept_id": "c", "status": "proposed",
                      "provenance_type": "proposed", "forms": [{"hu": "eszköz", "cs": "mock"}],
                      "lemma": "eszköz", "gloss": "device", "evidence_ids": ["p"]}
    slot = {"pos": "noun", "inflection": "base", "number": "singular",
            "domain": "work", "restriction": "device", "sense": "device",
            "review_ref": "mock-slot"}
    template = {"id": "tpl", "hu": "A {slot} működik.", "cs_text": "{slot} target",
                "slot": slot, "parent_ids": ["p"], "group_id": "g", "split": "train",
                "source_id": "s", "rights_ref": "r"}
    plan = {"template_id": "tpl", "concept_id": "c", "form_index": 0,
            "compatibility": slot | {"status": "accepted", "review_ref": "mock-review",
                                     "template_sha256": digest(template),
                                     "concept_sha256": digest(concept)}}
    context = {"assignments": [{"id": "p", "split": "train", "group_id": "g"}],
               "ancestry": {}, "registry": registry}
    return [template], {"p": parent}, {"c": concept}, [plan], context


def test_generate_and_write(tmp_path):
    templates, parents, concepts, plans, context = fixture()
    rows, evidence, report = generate(templates, parents, concepts, plans, **context)
    assert len(rows) == 1
    assert rows[0]["provenance_type"] == "synthetic"
    assert rows[0]["quality_status"] == "unreviewed"
    assert evidence[0]["term_status"] == "proposed"
    write_bundle(tmp_path / "out", rows, evidence, report)
    assert (tmp_path / "out/synthetic_modern_substitution_candidates.jsonl").exists()


@pytest.mark.parametrize("change", ["heldout", "profile", "stale", "rights", "form"])
def test_reject_unsafe_substitutions(change):
    templates, parents, concepts, plans, context = fixture()
    if change == "heldout":
        context["assignments"][0]["split"] = "test"
    elif change == "profile":
        plans[0]["compatibility"]["number"] = "plural"
    elif change == "stale":
        concepts["c"]["gloss"] = "changed"
    elif change == "rights":
        context["registry"]["r"]["rights"]["train"]["value"] = "unknown"
    else:
        plans[0]["form_index"] = 2
    assert not generate(templates, parents, concepts, plans, **context)[0]


def test_invalid_bounds():
    templates, parents, concepts, plans, context = fixture()
    with pytest.raises(ValueError):
        generate(templates, parents, concepts, plans, **context, limit=0)
