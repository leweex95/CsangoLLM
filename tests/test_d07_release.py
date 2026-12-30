"""Synthetic tests for the balanced release boundary."""

from typing import Any

import pytest

from csango_llm.augmentation.release import build, write_bundle
from csango_llm.augmentation.templates import digest


def fixture() -> tuple[Any, Any, Any]:
    rights = {action: {"value": "allowed", "evidence": "MOCK_ONLY",
                       "evidence_date": "2026-01-01"} for action in
              ("collect", "store", "train", "evaluate", "external_process", "distribute_data",
               "distribute_derivatives", "distribute_weights")}
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    base = {"schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
            "lineage": ["p"], "rights_ref": "r", "language": None, "dialect": None,
            "settlement": None, "document_group": None, "speaker_group": None,
            "normalization_version": "v1"}
    parent = base | {"id": "p", "provenance_type": "attested", "quality_status": "accepted",
                     "hu": "A régi ház áll.", "cs_raw": "fixture target",
                     "cs_text": "fixture target", "target_origin": "attested",
                     "source_origin": "synthetic", "split": "train", "confidence": "medium"}
    candidate = base | {"id": "a", "provenance_type": "synthetic", "quality_status": "unreviewed",
                        "hu": "A gép működik.", "cs_raw": "A masina jár.",
                        "cs_text": "A masina jár.", "target_origin": "synthetic",
                        "source_origin": "synthetic", "split": "train", "confidence": "medium",
                        "generation_method": "mock", "generator_version": "v1",
                        "parent_ids": ["p"], "modern_concept_ids": ["c"]}
    concept = base | {"id": "lex", "concept_id": "c", "status": "attested",
                      "provenance_type": "attested", "quality_status": "accepted",
                      "forms": [{"hu": "gép", "cs": "masina"}], "lemma": "gép",
                      "gloss": "device", "evidence_ids": ["p"]}
    del concept["normalization_version"]
    streams = {"mock": [candidate]}
    steward = {"steward_ref": "mock", "candidates_sha256": digest([candidate]),
               "results": {"a": "clear"}}
    context = {"assignments": [{"id": "p", "group_id": "g", "split": "train"}],
               "ancestry": {}, "registry": registry, "concepts": {"c": concept},
               "steward": steward, "steward_sha256": digest(steward),
               "domains": {"c": "work"}, "templates": {"a": "tpl"}}
    return [parent], streams, context


def test_release_and_local_bundle(tmp_path):
    parents, streams, context = fixture()
    rows, report = build(parents, streams, **context)
    assert len(rows) == 1
    assert report["weak_source_count"] == 1
    assert report["authentic_count"] == 0
    write_bundle(tmp_path / "out", rows, report)
    assert (tmp_path / "out/synthetic_train.jsonl").exists()
    with pytest.raises(FileExistsError):
        write_bundle(tmp_path / "out", rows, report)


def test_steward_must_bind_and_cover_every_candidate():
    parents, streams, context = fixture()
    context["steward"]["results"]["a"] = "collision"
    with pytest.raises(ValueError, match="steward"):
        build(parents, streams, **context)
    context["steward_sha256"] = digest(context["steward"])
    rows, report = build(parents, streams, **context)
    assert not rows
    assert report["rejected"]["held_out_collision"] == 1


def test_no_heldout_or_unlicensed_parent():
    parents, streams, context = fixture()
    parents[0]["split"] = "test"
    with pytest.raises(PermissionError):
        build(parents, streams, **context)
    parents, streams, context = fixture()
    context["registry"]["r"]["rights"]["train"]["value"] = "unknown"
    with pytest.raises(PermissionError):
        build(parents, streams, **context)


def test_unknown_collision_is_excluded():
    parents, streams, context = fixture()
    context["steward"]["results"]["a"] = "unchecked"
    context["steward_sha256"] = digest(context["steward"])
    rows, _ = build(parents, streams, **context)
    assert not rows
