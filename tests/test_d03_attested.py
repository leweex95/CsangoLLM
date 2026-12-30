"""Artificial examples for reviewed, train-only lexical substitution."""

import json
from copy import deepcopy
from dataclasses import replace
from typing import Any

import pytest

from csango_llm.augmentation.framework import Config, Context
from csango_llm.augmentation.generators.attested import AttestedSubstitution, run_pilot
from csango_llm.augmentation.templates import digest


def fixture() -> dict[str, Any]:
    rights = {k: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
              for k in ("collect", "store", "train", "evaluate", "external_process",
                        "distribute_data", "distribute_derivatives", "distribute_weights")}
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    base = {"schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
            "lineage": ["source"], "rights_ref": "r", "language": None, "dialect": None,
            "settlement": None, "provenance_type": "attested", "document_group": None,
            "speaker_group": None, "quality_status": "accepted", "target_origin": "attested",
            "source_origin": "synthetic", "split": "train", "confidence": "medium",
            "normalization_version": "v1"}
    parents = [base | {"id": "p1", "hu": "A gép áll.", "cs_raw": "A gép áll.",
                       "cs_text": "A gép áll."},
               base | {"id": "p2", "hu": "A motor áll.", "cs_raw": "A motor vesztegel.",
                       "cs_text": "A motor vesztegel."}]
    assignments = [{"id": p["id"], "group_id": "g" + p["id"], "split": "train",
                    "source_id": "s"} for p in parents]
    slot = {"pos": "verb", "sense": "fixture stopped", "inflection": "present",
            "number": "singular", "domain": "fixture", "restriction": "machine",
            "review_ref": "fixture-template-review"}
    template = {"hu": "A gép {slot}.", "cs_text": "A gép {slot}.", "slot": slot,
                "parent_ids": ["p1"], "group_id": "gp1", "split": "train",
                "source_id": "s", "rights_ref": "r", "source_origin": "synthetic",
                "target_origin": "attested", "provenance_type": "derived_template"}
    template["id"] = "tpl-" + digest(template)
    entry = {"id": "lex1", "schema_version": "1.0.0", "source_id": "s",
             "source_locator": "loc", "lineage": ["p2"], "rights_ref": "r",
             "language": None, "dialect": None, "settlement": None,
             "provenance_type": "attested", "document_group": None, "speaker_group": None,
             "quality_status": "accepted", "forms": [{"hu": "áll", "cs": "áll"},
                                                      {"hu": "áll", "cs": "vesztegel"}],
             "lemma": "fixture", "gloss": "fixture", "evidence_ids": ["p2"]}
    annotation = {k: v for k, v in slot.items() if k != "review_ref"} | {
        "hu": "áll", "cs": "vesztegel", "status": "accepted", "review_ref": "fixture-form",
        "lexicon_sha256": digest(entry)}
    return {"templates": [template], "annotations": {"lex1": [annotation]}, "parents": parents,
            "lexicon": [entry], "concepts": {}, "assignments": assignments, "ancestry": {},
            "registry": registry}


def context(args):
    return Context(args["parents"][0], (args["parents"][1],), (args["lexicon"][0],),
                   attempt=0, seed=42, domain=None)


def test_reviewed_exact_forms_and_evidence():
    args = fixture()
    generator = AttestedSubstitution(args["templates"], args["annotations"])
    choice = generator.choose(context(args))
    assert choice is not None
    assert choice.draft.hu == "A gép áll."
    assert choice.draft.cs_text == "A gép vesztegel."
    assert choice.lexicon_id == "lex1" and choice.example_ids == ("p2",)
    assert choice.template_id == args["templates"][0]["id"]


@pytest.mark.parametrize("field,value", [
    ("sense", "other"), ("inflection", "past"), ("number", "plural"),
    ("restriction", "other"), ("status", "uncertain"), ("lexicon_sha256", "wrong"),
    ("cs", "invented"),
])
def test_abstains_for_unreviewed_or_incompatible_forms(field, value):
    args = fixture()
    args["annotations"]["lex1"][0][field] = value
    generator = AttestedSubstitution(args["templates"], args["annotations"])
    assert generator.choose(context(args)) is None


def test_bad_template_and_heldout_parent_rejected():
    args = fixture()
    broken = deepcopy(args["templates"])
    broken[0]["hu"] = "modified"
    with pytest.raises(ValueError):
        AttestedSubstitution(broken, args["annotations"])
    generator = AttestedSubstitution(args["templates"], args["annotations"])
    ctx = context(args)
    heldout = replace(ctx, parent=dict(ctx.parent) | {"split": "test"})
    with pytest.raises(ValueError):
        generator.choose(heldout)


def test_pilot_records_evidence_and_ablation(tmp_path):
    args = fixture()
    original = deepcopy(args)
    receipt = run_pilot(**args, work=tmp_path / "pilot",
                        config=Config(target=1, max_attempts=4, batch_size=1))
    assert args == original
    assert receipt["count"] == 1
    assert not receipt["quality_gain_established"]
    assert receipt["ablation"]["contexts"] >= 1
    rows = [json.loads(s) for s in (tmp_path / "pilot/synthetic_attested_candidates.jsonl")
            .read_text(encoding="utf-8").splitlines()]
    evidence = [json.loads(s) for s in (tmp_path / "pilot/d03_evidence.jsonl")
                .read_text(encoding="utf-8").splitlines()]
    assert rows[0]["split"] == "train" and rows[0]["provenance_type"] == "synthetic"
    assert evidence[0]["candidate_id"] == rows[0]["id"]
    assert evidence[0]["lexicon_id"] in rows[0]["lineage"]


def test_pilot_rejects_heldout_evidence(tmp_path):
    args = fixture()
    args["assignments"][1]["split"] = "validation"
    with pytest.raises(PermissionError):
        run_pilot(**args, work=tmp_path / "pilot")
