"""Self-authored D01 fixture tests."""

import json
from pathlib import Path

import pytest

from csango_llm.augmentation.framework import Config, Draft, generate


def inputs():
    rights = {
        action: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
        for action in (
            "collect", "store", "train", "evaluate", "external_process", "distribute_data",
            "distribute_derivatives", "distribute_weights",
        )
    }
    registry = {"r": {"id": "r", "schema_version": "1.0.0", "source_locator": "s",
                      "rights": rights}}
    base = {
        "schema_version": "1.0.0", "source_id": "s", "source_locator": "loc",
        "lineage": ["source"], "rights_ref": "r", "language": None, "dialect": None,
        "settlement": None, "provenance_type": "attested", "document_group": None,
        "speaker_group": None, "quality_status": "accepted", "cs_raw": "fixture target",
        "cs_text": "fixture target", "target_origin": "attested", "source_origin": "synthetic",
        "split": "train", "confidence": "medium", "normalization_version": "v1",
    }
    parents = [base | {"id": "p1", "hu": "A gép működik."},
               base | {"id": "p2", "hu": "A gép áll."},
               base | {"id": "p3", "hu": "A gép jár."}]
    assignments = [{"id": p["id"], "group_id": "g1" if p["id"] != "p3" else "g2",
                    "split": "train"} for p in parents]
    return {"parents": parents, "lexicon": [], "concepts": {}, "assignments": assignments,
            "ancestry": {}, "registry": registry, "generator_version": "fixture-v1",
            "method": "fixture", "config": Config(target=3, max_attempts=3, batch_size=1)}


def test_train_only_retrieval_and_lineage(tmp_path: Path):
    args = inputs()
    observed = []

    def generator(ctx):
        observed.append(ctx)
        return Draft(ctx.parent["hu"], "fixture output")

    manifest = generate(**args, generator=generator, work=tmp_path / "run")
    assert manifest["candidates"] == 3
    assert manifest["target_reached"]
    for ctx in observed:
        assert all(r["id"] != ctx.parent["id"] for r in ctx.examples)
        if ctx.parent["id"] in ("p1", "p2"):
            assert all(r["id"] == "p3" for r in ctx.examples)
    rows = [json.loads(line) for line in (tmp_path / "run/candidates.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert all(r["provenance_type"] == "synthetic" and r["split"] == "train" for r in rows)
    assert all(r["parent_ids"][0] in ("p1", "p2", "p3") for r in rows)


def test_refuse_held_out_and_unverified_rights(tmp_path: Path):
    args = inputs()
    args["assignments"][0]["split"] = "test"
    with pytest.raises(PermissionError):
        generate(**args, generator=lambda _: None, work=tmp_path / "bad")
    args = inputs()
    args["registry"]["r"]["rights"]["train"]["value"] = "unknown"
    with pytest.raises(PermissionError):
        generate(**args, generator=lambda _: None, work=tmp_path / "bad")


def test_resume_and_changed_inputs(tmp_path: Path):
    args = inputs()
    work = tmp_path / "run"

    def interrupted(ctx):
        if ctx.attempt == 1:
            raise RuntimeError("interrupted fixture")
        return Draft(ctx.parent["hu"], "fixture output")

    with pytest.raises(RuntimeError):
        generate(**args, generator=interrupted, work=work)
    checkpoint = json.loads((work / "checkpoint.json").read_text(encoding="utf-8"))
    assert checkpoint["attempts"] == 1
    manifest = generate(**args, generator=lambda ctx: Draft(ctx.parent["hu"], "fixture output"),
                        work=work, resume=True)
    assert manifest["candidates"] == 3
    args["generator_version"] = "changed"
    with pytest.raises(ValueError):
        generate(**args, generator=lambda _: None, work=work, resume=True)


def test_attempt_limit_and_no_retrieval(tmp_path: Path):
    args = inputs()
    args["config"] = Config(target=2, max_attempts=3, retrieval=0)
    contexts = []
    manifest = generate(**args, generator=lambda ctx: contexts.append(ctx), work=tmp_path / "run")
    assert manifest["attempts"] == 3 and manifest["rejected"] == 3
    assert not manifest["target_reached"]
    assert all(not c.examples and not c.lexicon for c in contexts)


def test_quota_and_invalid_config(tmp_path: Path):
    args = inputs()
    args["domains"] = {"p1": "work", "p2": "work", "p3": "work"}
    args["config"] = Config(target=3, max_attempts=3, domain_quotas={"work": 1})
    manifest = generate(**args, generator=lambda ctx: Draft(ctx.parent["hu"], "fixture output"),
                        work=tmp_path / "run")
    assert manifest["candidates"] == 1
    with pytest.raises(ValueError):
        Config(batch_size=0)


def test_fixture_cli_hash(tmp_path: Path):
    import hashlib
    import subprocess
    import sys

    args = inputs()
    args.pop("config")
    args.update({"fixture": True, "drafts": {
        p["id"]: {"hu": p["hu"], "cs_text": "fixture output"} for p in args["parents"]
    }, "config": {"target": 3, "max_attempts": 3}})
    bundle = tmp_path / "bundle.json"
    bundle.write_text(json.dumps(args), encoding="utf-8")
    sha = hashlib.sha256(bundle.read_bytes()).hexdigest()
    subprocess.run([sys.executable, "-m", "csango_llm.augmentation.framework",
                    str(bundle), sha, str(tmp_path / "run")], check=True)
    assert (tmp_path / "run/manifest.json").exists()
