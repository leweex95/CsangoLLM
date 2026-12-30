"""Entirely self-authored examples; B07 attestation fields are simulated."""

import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from csango_llm.evaluation.benchmark import canonical, digest, freeze, open_split
from csango_llm.evaluation.benchmark_runner import evaluate
from csango_llm.evaluation.metrics import assessment, chrf_pp, ter
from csango_llm.evaluation.runner import ModelConfig


def fixture(root: Path):
    examples = [
        ("A tó hideg.", "A tó hideg vala."),
        ("Kenyér kell.", "Kenyér kell nekünk."),
        ("Nyílik az ajtó.", " Nyílik az ajtó. "),
        ("Fúj a szél.", "Erősen fúj a szél."),
        ("A ló fut.", "Fut a ló."),
        ("Esik az eső.", "Hull az eső."),
        ("Süt a nap.", "A nap süt."),
        ("Kék a kendő.", "A kendő kék."),
        ("Megjött a busz.", "A busz megjött."),
        ("Zöld a fa.", "A fa zöld."),
        ("Szól a csengő.", "Cseng a csengő."),
        ("Kész a leves.", "A leves kész."),
    ]
    rows = [
        {
            "id": f"p{i:02}",
            "source_id": "self-authored-fixture",
            "source_locator": f"fixture:{i}",
            "rights_ref": "fixture-only",
            "lineage": [],
            "language": "hu",
            "dialect": "simulated",
            "settlement": ["Szabófalva", "Kelgyest", "Jugán"][i % 3],
            "provenance_type": "attested",
            "quality_status": "accepted",
            "source_origin": "attested",
            "target_origin": "attested",
            "document_group": f"doc{i}",
            "speaker_group": f"speaker{i}",
            "hu": hu,
            "cs_text": cs,
        }
        for i, (hu, cs) in enumerate(examples)
    ]
    # Simulate the B07 release format without requiring an unmerged WP.
    assignments = [
        {
            k: r[k]
            for k in (
                "id",
                "rights_ref",
                "settlement",
                "provenance_type",
                "quality_status",
                "document_group",
                "speaker_group",
            )
        }
        | {
            "split": "train" if i < 6 else "validation" if i < 9 else "test",
            "group_id": f"group{i}",
            "dataset_version": "fixture-v1",
        }
        for i, r in enumerate(rows)
    ]
    audit = {
        "cross_split_groups": [],
        "confirmed_cross_split_duplicates": 0,
        "cross_split_review_candidates": [],
        "minimum_groups_met": True,
        "exclusions": [],
        "exact_links": [],
        "near_links": [],
        "review_candidates": [],
    }

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    manifest = {
        "dataset_version": "fixture-v1",
        "input_kind": "sentence_pair",
        "assignment_sha256": sha(b"".join(canonical(r) + b"\n" for r in assignments)),
        "audit_sha256": sha(canonical(audit) + b"\n"),
        "record_hashes": {r["id"]: digest(r) for r in rows},
    }
    release = SimpleNamespace(assignments=assignments, audit=audit, manifest=manifest)
    files = {}
    for split in ("validation", "test"):
        ids = {r["id"] for r in release.assignments if r["split"] == split}
        data = b"".join(canonical(r) + b"\n" for r in rows if r["id"] in ids)
        (root / split).mkdir()
        (root / split / "records.jsonl").write_bytes(data)
        files[split] = {"sha256": hashlib.sha256(data).hexdigest(), "count": len(ids)}
    protocol = {
        "prompt": "Translate: {source}",
        "decoding": {"do_sample": False},
        "seed": 42,
        "bootstrap": 20,
        "base_model": "fixture-model",
        "base_revision": "fixture-rev-1",
        "comparisons": ["base", "mixed"],
        "primary_metric": "chrF++",
        "guardrail": "Review meaning_change and lexical errors on paired items.",
        "success_criterion": "Positive paired chrF++ with no increase in reviewed meaning errors.",
    }
    frozen = freeze(
        release.assignments,
        release.manifest,
        release.audit,
        files,
        {"fixture-only"},
        set(),
        protocol,
    )
    return frozen, release, files


def configs(frozen):
    p = frozen["protocol"]
    return {
        name: ModelConfig(
            p["base_model"],
            p["base_revision"],
            None if name == "base" else name,
            p["prompt"],
            p["decoding"],
            p["seed"],
        )
        for name in p["comparisons"]
    }


def test_metrics():
    assert chrf_pp(["hello world"], ["hello world"]) == pytest.approx(100)
    assert chrf_pp([""], ["hello"]) == 0
    assert ter(["a b c"], ["b c a"]) == pytest.approx(100 / 3)
    assert ter(["a x"], ["a b"]) == 50
    assert assessment(1, ["lexical", "omission"])["errors"] == ["lexical", "omission"]
    with pytest.raises(ValueError):
        assessment(3, [])
    with pytest.raises(ValueError):
        assessment(None, ["invented"])


def test_freeze_and_seal(tmp_path):
    frozen, release, files = fixture(tmp_path)
    assert digest({k: v for k, v in frozen.items() if k != "sha256"}) == frozen["sha256"]
    assert not frozen["test_target_met"]
    with pytest.raises(PermissionError):
        open_split(tmp_path, frozen, frozen["sha256"], "test")
    with pytest.raises(PermissionError):
        open_split(tmp_path, frozen, frozen["sha256"], "test", phase="E10")
    test = open_split(tmp_path, frozen, frozen["sha256"], "test", phase="E10", selected="mixed")
    assert len(test) == files["test"]["count"]
    with pytest.raises(ValueError, match="rights"):
        freeze(
            release.assignments,
            release.manifest,
            release.audit,
            files,
            set(),
            set(),
            frozen["protocol"],
        )
    with pytest.raises(ValueError, match="quarantined"):
        freeze(
            release.assignments,
            release.manifest,
            release.audit,
            files,
            {"fixture-only"},
            {release.assignments[0]["id"]},
            frozen["protocol"],
        )
    (tmp_path / "validation" / "records.jsonl").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        open_split(tmp_path, frozen, frozen["sha256"], "validation")


def test_paired_runner_and_cli(tmp_path):
    frozen, _, _ = fixture(tmp_path)
    cfg = configs(frozen)
    seen = {"base": [], "mixed": []}

    def model(prompt, config):
        seen[config.adapter or "base"].append(prompt)
        if config.adapter is None:
            raise TimeoutError
        return "fixture translation"

    result = evaluate(
        tmp_path,
        frozen,
        frozen["sha256"],
        "validation",
        cfg,
        dict.fromkeys(cfg, model),
        reviewer=lambda *_: (1, ["lexical"]),
    )
    assert seen["base"] == seen["mixed"]
    assert result["runs"]["base"]["overall"]["failures"] == len(seen["base"])
    assert result["runs"]["mixed"]["overall"]["semantic_mean"] == 1
    assert result["runs"]["mixed"]["villages"]
    assert "mixed" in result["paired"]
    cfg["mixed"] = replace(cfg["mixed"], revision="different")
    with pytest.raises(ValueError, match="settings"):
        evaluate(tmp_path, frozen, frozen["sha256"], "validation", cfg, dict.fromkeys(cfg, model))

    cfg = configs(frozen)
    rows = open_split(tmp_path, frozen, frozen["sha256"], "validation")
    prompts = {"Translate: " + r["hu"]: r["cs_text"] for r in rows}
    (tmp_path / "manifest.json").write_bytes(canonical(frozen))
    (tmp_path / "fixture.json").write_bytes(canonical(dict.fromkeys(cfg, prompts)))
    output = tmp_path / "report.json"
    env = os.environ | {"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    subprocess.run(
        [
            sys.executable,
            "-m",
            "csango_llm.evaluation.benchmark_runner",
            str(tmp_path),
            str(tmp_path / "manifest.json"),
            frozen["sha256"],
            str(tmp_path / "fixture.json"),
            str(output),
        ],
        check=True,
        env=env,
    )
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["run_kind"] == "fixture"
    assert report["runs"]["base"]["overall"]["scores"]["exact_match"] == 1
    assert report["paired"]["mixed"]["chrF++_minus_base"] == 0
    assert "cs_text" not in output.read_text(encoding="utf-8")


def test_e10_receipt_and_frozen_manifest(tmp_path):
    frozen, _, _ = fixture(tmp_path)
    cfg = configs(frozen)
    def model(prompt: str, config: ModelConfig) -> str:
        return "fixture"

    models = dict.fromkeys(cfg, model)
    with pytest.raises(ValueError, match="checksum"):
        evaluate(
            tmp_path,
            frozen | {"dataset_version": "changed"},
            frozen["sha256"],
            "validation",
            cfg,
            models,
        )
    evaluate(tmp_path, frozen, frozen["sha256"], "test", cfg, models, phase="E10", selected="mixed")
    with pytest.raises(FileExistsError):
        evaluate(
            tmp_path, frozen, frozen["sha256"], "test", cfg, models, phase="E10", selected="mixed"
        )


@pytest.mark.parametrize("field", ["hu", "cs_text"])
def test_model_view_preflight_before_any_calls(tmp_path, monkeypatch, field):
    import csango_llm.evaluation.benchmark_runner as runner

    frozen, _, _ = fixture(tmp_path)
    cfg = configs(frozen)
    rows = open_split(tmp_path, frozen, frozen["sha256"], "validation")
    rows[-1][field] += " [unreviewed]"
    monkeypatch.setattr(runner, "open_split", lambda *args, **kwargs: rows)
    calls = []
    with pytest.raises(ValueError, match="unverified_brackets"):
        runner.evaluate(tmp_path, frozen, frozen["sha256"], "validation", cfg,
                        dict.fromkeys(cfg, lambda *args: calls.append(args) or "target"))
    assert not calls


def test_model_view_preserves_evidence_and_rejects_predictions(tmp_path):
    frozen, _, _ = fixture(tmp_path)
    cfg = configs(frozen)
    rows = open_split(tmp_path, frozen, frozen["sha256"], "validation")
    rows[0]["cs_raw"] = "fixture [editor evidence]"
    from csango_llm.evaluation.benchmark_runner import require_model_view

    require_model_view(rows)
    assert rows[0]["cs_raw"] == "fixture [editor evidence]"
    result = evaluate(tmp_path, frozen, frozen["sha256"], "validation", cfg,
                      dict.fromkeys(cfg, lambda *_: "target [note]"))
    assert result["runs"]["base"]["overall"]["failures"] == len(rows)
