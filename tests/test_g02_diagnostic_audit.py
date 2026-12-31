import hashlib
import json
import shutil

import pytest
from test_h04_saved_rescore import fixture

from csango_llm.evaluation.diagnostic_audit import audit_diagnostics
from csango_llm.selection.promotion import compare, digest
from csango_llm.training.research_data import load


def test_diagnostic_receipts_reconcile(tmp_path):
    snapshot, upload, run = fixture(tmp_path)
    operation = tmp_path / "operation"
    operation.mkdir()
    shutil.copytree(upload, operation / "dataset")
    _, rows, meta = load(snapshot / "manifest.json")
    protocol = {"prompt": "{source}", "decoding": {"max_new_tokens": 128, "do_sample": False}}
    policy = {"minimum_gain": 1.0, "bootstrap": 1000, "seed": 42}

    def write(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    candidates = []
    baseline = None
    for name in ("qwen17", "qwen4"):
        target = operation / "outputs/csango-paired-baselines" / name
        shutil.copytree(run, target)
        saved = json.loads((target / "selection.json").read_bytes())
        report = {"model": "fixture", "revision": "rev", "train_count": 1,
                  "validation_count": 1, "validation_chrf_plusplus": 100.0}
        write(target / "report.json", report)
        saved["report_sha256"] = hashlib.sha256((target / "report.json").read_bytes()).hexdigest()
        write(target / "adapter/adapter_config.json", {"base_model_name_or_path": "fixture"})
        saved["adapter_files"]["adapter_config.json"] = hashlib.sha256(
            (target / "adapter/adapter_config.json").read_bytes()
        ).hexdigest()
        saved["baseline_records"] = (
            [{"output": "wrong", "failed": False, "latency_ms": 1}]
            if name == "qwen17" else None
        )
        saved["records"][0]["latency_ms"] = 2
        write(target / "selection.json", saved)
        training_dir = operation / "selection-runs" / name
        training_dir.mkdir(parents=True)
        shutil.copytree(target / "adapter", training_dir / "adapter")
        training = {
            "fixture_run": name,
            "identity": {"config": {"model_id": "fixture", "revision": "rev"},
                         "data": {"manifest_sha256": meta["manifest_sha256"],
                                  "split_sha256": meta["split_sha256"]}},
            "export_sha256": saved["adapter_files"],
            "source_report_sha256": saved["report_sha256"],
        }
        write(training_dir / "training_report.json", training)
        identity = hashlib.sha256((training_dir / "training_report.json").read_bytes()).hexdigest()
        envelope = {"model_identity": identity, "protocol": protocol,
                    "manifest_sha256": meta["manifest_sha256"],
                    "records": [saved["records"][0] | {"id": rows[0]["id"]}]}
        candidates.append(envelope)
        if saved["baseline_records"]:
            record = saved["baseline_records"][0] | {"id": rows[0]["id"]}
            baseline = envelope | {"model_identity": "base", "records": [record]}
    assert baseline is not None
    decision = compare(snapshot, baseline, candidates, policy)
    write(operation / "selection-config.json", {"protocol": protocol,
          "manifest_sha256": meta["manifest_sha256"], "policy_sha256": digest(policy)})
    write(operation / "selection-decision.json", decision)
    result = audit_diagnostics(snapshot, operation)
    assert all(result["checks"].values())
    assert all(m["adapter_hashes_match"] for m in result["models"].values())
    assert result["status"] == "PARTIAL"
    decision["policy_sha256"] = "changed"
    write(operation / "selection-decision.json", decision)
    with pytest.raises(ValueError, match="policy"):
        audit_diagnostics(snapshot, operation)
