"""Synthetic fixtures for reviewed, train-only template extraction."""

from copy import deepcopy
from typing import Any

import pytest

from csango_llm.augmentation.templates import digest, extract, write_bundle


def fixture() -> tuple[Any, Any, Any]:
    rights = {action: {"value": "allowed", "evidence": "fixture",
                       "evidence_date": "2026-01-01"} for action in
              ("collect", "store", "train", "evaluate", "external_process", "distribute_data",
               "distribute_derivatives", "distribute_weights")}
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    base = {"schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
            "lineage": ["source"], "rights_ref": "r", "language": None, "dialect": None,
            "settlement": None, "provenance_type": "attested", "document_group": None,
            "speaker_group": None, "quality_status": "accepted", "cs_raw": "fixture target",
            "cs_text": "fixture target", "target_origin": "attested",
            "source_origin": "synthetic", "split": "train", "confidence": "medium",
            "normalization_version": "v1"}
    parents = [base | {"id": f"p{i}", "hu": f"A gép {verb}."}
               for i, verb in enumerate(("áll", "jár", "működik"), 1)]
    assignments = [{"id": p["id"], "group_id": "g1" if p["id"] != "p3" else "g2",
                    "split": "train", "source_id": "s"} for p in parents]
    annotations = {p["id"]: [{"parent_sha256": digest(p), "status": "accepted",
                               "role": "respondent", "complete": True,
                               "hu_span": [2, 5], "cs_span": [0, 7],
                               "pos": "noun", "sense": "fixture sense", "inflection": "base",
                               "number": "singular", "domain": "fixture",
                               "restriction": "fixture class", "review_ref": "fixture-review"}]
                   for p in parents}
    return parents, annotations, {"assignments": assignments, "ancestry": {}, "registry": registry}


def test_extract_balances_and_preserves_input(tmp_path):
    parents, annotations, kwargs = fixture()
    before = deepcopy(parents)
    templates, report = extract(parents, annotations, **kwargs, per_group=1)
    assert len(templates) == 2
    assert report["by_group"] == {"g1": 1, "g2": 1}
    assert all("{slot}" in t["hu"] and "{slot}" in t["cs_text"] for t in templates)
    assert parents == before
    write_bundle(tmp_path / "bundle", templates, report)
    assert (tmp_path / "bundle/sentence_templates.jsonl").exists()


def test_reject_heldout_and_rights():
    parents, annotations, kwargs = fixture()
    kwargs["assignments"][0]["split"] = "test"
    with pytest.raises(PermissionError):
        extract(parents, annotations, **kwargs)
    parents, annotations, kwargs = fixture()
    kwargs["registry"]["r"]["rights"]["train"]["value"] = "unknown"
    with pytest.raises(PermissionError):
        extract(parents, annotations, **kwargs)


def test_unreviewed_and_partial_spans_are_unusable():
    parents, annotations, kwargs = fixture()
    annotations["p1"][0]["status"] = "uncertain"
    annotations["p2"][0]["hu_span"] = [2, 4]
    annotations["p3"][0]["parent_sha256"] = "wrong"
    templates, report = extract(parents, annotations, **kwargs)
    assert not templates
    assert report["rejected"] == {"unreviewed_alignment": 2, "invalid_span": 1}


def test_duplicate_templates_and_bounds():
    parents, annotations, kwargs = fixture()
    parents[1]["hu"] = parents[0]["hu"]
    annotations["p2"][0]["parent_sha256"] = digest(parents[1])
    templates, report = extract(parents, annotations, **kwargs, limit=3)
    assert len(templates) == 2
    assert report["rejected"]["duplicate_template"] == 1
    with pytest.raises(ValueError):
        extract(parents, annotations, **kwargs, limit=0)
