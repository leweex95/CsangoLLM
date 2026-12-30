"""Self-authored evidence only; no model, dataset or GPU access."""

import hashlib
import json

import pytest

from csango_llm.evaluation.reproducibility import audit, verify_exports


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def fixture(tmp_path):
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    hashes = {}
    for name in ("adapter_model.safetensors", "adapter_config.json"):
        content = ("self-authored " + name).encode()
        (adapter / name).write_bytes(content)
        hashes[name] = hashlib.sha256(content).hexdigest()
    protocol = {
        "base_model": "fixture-model", "base_revision": "a" * 40,
        "prompt": "Translate: {source}", "decoding": {"do_sample": False}, "seed": 42,
    }
    config = {
        "base_model": "fixture-model", "revision": "a" * 40, "prompt": protocol["prompt"],
        "decoding": protocol["decoding"], "seed": 42, "adapter": "mixed-adapter",
    }
    training = {
        "identity": {
            "mode": "mixed", "runner_sha256": "b" * 64,
            "config": {"model_id": "fixture-model", "revision": "a" * 40, "seed": 42},
            "data": {"manifest_sha256": "c" * 64, "schema_sha256": "d" * 64,
                     "split_sha256": {"train": "e" * 64, "validation": "f" * 64}},
        },
        "versions": dict.fromkeys(("torch", "transformers", "peft", "bitsandbytes",
                                   "accelerate", "jsonschema"), "fixture"),
        "gpu": "fixture", "cuda": "fixture", "elapsed_seconds": 1,
        "peak_allocated_bytes": 1, "losses": [1.0], "training_loss": 1.0,
        "validation_loss": 1.0, "adapter_updated": True, "checkpoint_reloaded": True,
        "inference_new_tokens": 1, "export_sha256": hashes, "checkpoint_sha256": {"a": "1" * 64},
    }
    metrics = [{"metric": "chrF++", "score": 40.0, "denominator": 1}]
    run = {
        "summary": {"model_config": json.dumps(config), "split": "validation",
                    "metrics": metrics, "latency_ms": 10},
        "overall": {"count": 1, "failures": 0, "scores": {"chrF++": 40.0}},
        "records": [{"record": {"run_id": "mixed", "example_id": "fixture-1",
                                "latency_ms": 10, "scores": [
                                    {"metric": "chrF++", "score": 40.0, "denominator": 1}
                                ]}, "failure": None}],
    }
    benchmark = {
        "run_kind": "real", "split": "validation", "manifest_sha256": "2" * 64,
        "protocol_sha256": digest(protocol),
        "runs": {"mixed": run, "base": {"overall": {"scores": {"chrF++": 41.0}}}},
        "paired": {"mixed": {"chrF++_minus_base": -1.0}},
    }
    evidence = {
        "code_commit": "3" * 40, "runner_sha256": "b" * 64,
        "training_manifest_sha256": "c" * 64, "validation_sha256": "f" * 64,
        "benchmark_manifest_sha256": "2" * 64, "protocol": protocol,
        "adapter_reference": "mixed-adapter", "adapter_export_sha256": digest(hashes),
        "training_prompt_sha256": "4" * 64, "selection_split": "validation",
        "selected_variant": "mixed", "evaluation_rights_reviewed": True,
        "model_license_reviewed": True, "f06_identity_verified": True,
        "comparison_notes_reviewed": True,
    }
    return training, benchmark, evidence, adapter


def test_reconciles_supplied_evidence(tmp_path):
    training, benchmark, evidence, adapter = fixture(tmp_path)
    result = audit(training, benchmark, evidence, adapter, variant="mixed")
    assert result["status"] == "checks_passed"
    assert result["non_improvement"] is True
    assert result["paired_chrf_delta"] == -1
    assert "fixture translation" not in json.dumps(result)


@pytest.mark.parametrize("change,blocker", [
    ("fixture", "real_training"), ("benchmark", "real_benchmark"),
    ("hash", "export_hashes"), ("metric", "metric_reconciliation"),
    ("seal", "selection_and_seal"), ("rights", "rights_and_inference_review"),
    ("prompt", "model_and_prompt_match"), ("delta", "paired_reconciliation"),
])
def test_missing_or_mismatched_evidence_blocks(tmp_path, change, blocker):
    training, benchmark, evidence, adapter = fixture(tmp_path)
    if change == "fixture":
        training["identity"]["mode"] = "fixture"
    elif change == "benchmark":
        benchmark["run_kind"] = "fixture"
    elif change == "hash":
        (adapter / "adapter_model.safetensors").write_bytes(b"changed")
    elif change == "metric":
        benchmark["runs"]["mixed"]["overall"]["scores"]["chrF++"] = 80
    elif change == "seal":
        benchmark["split"] = benchmark["runs"]["mixed"]["summary"]["split"] = "test"
    elif change == "rights":
        evidence.pop("evaluation_rights_reviewed")
    elif change == "prompt":
        evidence["protocol"]["prompt"] = "changed"
    else:
        benchmark["paired"]["mixed"]["chrF++_minus_base"] = 10
    result = audit(training, benchmark, evidence, adapter, variant="mixed")
    assert result["status"] == "blocked" and blocker in result["blockers"]


def test_exports_cannot_escape_directory(tmp_path):
    _, _, _, adapter = fixture(tmp_path)
    hashes = {"adapter_model.safetensors": "1" * 64, "adapter_config.json": "2" * 64,
              "../outside": "3" * 64}
    assert not verify_exports(adapter, hashes)
