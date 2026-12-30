"""Synthetic-only tests for bounded modern-domain generation."""

import json
from copy import deepcopy
from typing import Any

import pytest

from contracts.validate import check
from csango_llm.augmentation.framework import Config
from csango_llm.augmentation.generators.modern_domain import (
    load_c08,
    run_pilot,
    screened_for_d06,
    sha,
)
from csango_llm.augmentation.templates import digest


def pack(rows):
    return b"".join((json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n").encode()
                    for r in rows)


def fixture() -> dict[str, Any]:
    meta: list[dict[str, Any]] = [{"schema_version": "1", "id": "hu-computing-001", "lemma": "gép",
             "sense": "fixture machine", "pos": "noun", "domain": "computing",
             "priority": 1, "context": "A gép működik.", "lexicon_status": "unknown"},
            {"schema_version": "1", "id": "hu-healthcare-001", "lemma": "rendelő",
             "sense": "fixture clinic", "pos": "noun", "domain": "healthcare",
             "priority": 1, "context": "A rendelő működik.", "lexicon_status": "unknown"}]
    rows: list[dict[str, Any]] = []
    prov: list[dict[str, Any]] = []
    for m in meta:
        row = {"id": "lex-" + m["id"], "schema_version": "1.0.0", "source_id": "s",
               "source_locator": "fixture", "lineage": [m["id"]], "rights_ref": "r",
               "language": "hu", "dialect": None, "settlement": None,
               "provenance_type": "proposed", "document_group": None, "speaker_group": None,
               "quality_status": "unreviewed", "forms": [{"hu": m["lemma"], "cs": "tesztforma"}],
               "lemma": m["lemma"], "gloss": m["sense"], "evidence_ids": [m["id"]],
               "concept_id": m["id"], "status": "proposed"}
        rows.append(row)
        prov.append({"concept_id": m["id"], "screening": "automatically_screened",
                     "selected_origin": "descriptive_paraphrase",
                     "gate_review": {"decision": "plausible", "synthetic_use": "allowed",
                                     "semantic_check": "aligned", "spelling_check": "checked",
                                     "form": "tesztforma", "rights_reference": "fixture",
                                     "review_reference": "fixture"}})
    lex, provenance, concepts = pack(rows), pack(prov), pack(meta)
    manifest = json.dumps({"status": "partial", "sha256": {
        "modern_lexicon.jsonl": sha(lex), "modern_lexicon_provenance.jsonl": sha(provenance)},
        "input_sha256": {"concepts": sha(concepts)}}).encode()
    bundle = load_c08(manifest=manifest, manifest_sha256=sha(manifest), lexicon=lex,
                      provenance=provenance, concepts=concepts)
    rights = {k: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
              for k in ("collect", "store", "train", "evaluate", "external_process",
                        "distribute_data", "distribute_derivatives", "distribute_weights")}
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    parent = {"id": "p1", "schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
              "lineage": ["source"], "rights_ref": "r", "language": "hu",
              "dialect": "Northern Csángó", "settlement": None, "provenance_type": "attested",
              "document_group": None, "speaker_group": None, "quality_status": "accepted",
              "hu": "A gép és a rendelő működik.", "cs_raw": "fixture target",
              "cs_text": "fixture target", "target_origin": "attested",
              "source_origin": "synthetic",
              "split": "train", "confidence": "medium", "normalization_version": "v1"}
    assignments = [{"id": "p1", "group_id": "g1", "split": "train"}]
    clearances = {r["concept_id"]: {"status": "approved_for_synthetic_generation",
                   "digest": digest([r, p]), "rights_ref": "r", "overlap_review_ref": "fixture"}
                  for r, p in zip(rows, prov, strict=True)}
    realizations = {r["concept_id"]: [{
        "status": "accepted", "review_ref": "fixture-form", "concept_sha256": digest(r),
        "base_form": r["forms"][0], "origin": "proposed", "hu": r["lemma"], "cs": "tesztforma",
        "pos": "noun", "case": "nominative", "number": "singular", "semantic_class": "facility",
    }] for r in rows}
    frames = [{"id": "f1", "domain": d, "pos": "noun", "case": "nominative",
               "number": "singular", "semantic_class": "facility", "act": "statement",
               "tense": "present", "polarity": "positive", "hu": "A {term} működik.",
               "cs": "A {term} működik.", "review_ref": "fixture-frame", "status": "accepted"}
              for d in ("computing", "healthcare")]
    frames[1] |= {"id": "f2", "act": "question", "hu": "Működik a {term}?",
                  "cs": "Működik a {term}?"}
    return {"bundle": bundle, "clearances": clearances, "realizations": realizations,
            "frames": frames, "parents": [parent], "assignments": assignments, "ancestry": {},
            "registry": registry}


def test_pilot_is_synthetic_and_records_evidence(tmp_path):
    args = fixture()
    before = deepcopy(args)
    report = run_pilot(**args, work=tmp_path / "pilot", fixture=True,
                       config=Config(target=2, max_attempts=10))
    assert report["count"] == 2 and report["kind"] == "fixture"
    assert set(report["by_domain"]) == {"computing", "healthcare"}
    assert report["quality_gain_established"] is False
    assert report["bulk_scaling_allowed"] is False
    assert args == before
    path = tmp_path / "pilot/synthetic_modern_domain_candidates.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert all(r["split"] == "train" and r["target_origin"] == "synthetic" for r in rows)
    assert all(r["parent_ids"] == ["p1"] and r["modern_concept_ids"] for r in rows)
    assert all(not check("synthetic_pair", r) for r in rows)
    view = screened_for_d06(args["bundle"], args["clearances"], args["registry"],
                            args["assignments"], args["ancestry"])
    assert all(r["status"] == "proposed" and r["quality_status"] == "accepted"
               for r in view.values())
    assert all(r["quality_status"] == "unreviewed" for r in args["bundle"].rows.values())


def test_no_clearance_or_incompatible_forms_excluded(tmp_path):
    args = fixture()
    args["clearances"] = {}
    report = run_pilot(**args, work=tmp_path / "blocked", fixture=True)
    assert report["count"] == 0
    args = fixture()
    for forms in args["realizations"].values():
        forms[0]["number"] = "plural"
    assert run_pilot(**args, work=tmp_path / "plural", fixture=True)["count"] == 0


def test_reject_heldout_and_unverified_rights(tmp_path):
    args = fixture()
    args["assignments"][0]["split"] = "test"
    with pytest.raises(PermissionError):
        run_pilot(**args, work=tmp_path / "heldout", fixture=True)
    args = fixture()
    args["registry"]["r"]["rights"]["train"]["value"] = "unknown"
    with pytest.raises(PermissionError):
        run_pilot(**args, work=tmp_path / "rights", fixture=True)


def test_no_retrieval_no_grounded_output_and_bounded_caps(tmp_path):
    args = fixture()
    report = run_pilot(**args, work=tmp_path / "no-retrieval", fixture=True,
                       config=Config(target=2, max_attempts=10, retrieval=0))
    assert report["count"] == 0 and report["rejected"]["no_train_context"] == 2
    assert report["retrieval_comparison"]["baseline_rendered"] == 2
    with pytest.raises(ValueError):
        run_pilot(**args, work=tmp_path / "large", fixture=True, config=Config(target=301))


def test_tampered_clearance_and_context_are_not_used(tmp_path):
    args = fixture()
    for value in args["clearances"].values():
        value["digest"] = "changed"
    assert run_pilot(**args, work=tmp_path / "tampered", fixture=True)["count"] == 0
    args = fixture()
    args["frames"][0]["hu"] = "{term} {term}"
    with pytest.raises(ValueError):
        run_pilot(**args, work=tmp_path / "bad-frame", fixture=True)


def test_determinism(tmp_path):
    args = fixture()
    first = run_pilot(**args, work=tmp_path / "one", fixture=True)
    second = run_pilot(**args, work=tmp_path / "two", fixture=True)
    assert first == second
