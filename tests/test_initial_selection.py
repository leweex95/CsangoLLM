import hashlib
import json
import sys
from types import SimpleNamespace

import pytest

from csango_llm.deployment.local import package
from csango_llm.orchestration import pipeline


def test_initial_pipeline_compares_unadapted_default(tmp_path, monkeypatch):
    root = tmp_path / "operations"
    root.mkdir()
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    (snapshot / "manifest.json").write_bytes(b"{}")
    (snapshot / "train.jsonl").write_bytes(b"")
    output = root / "run"
    monkeypatch.setitem(
        sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda: None))
    )
    monkeypatch.setattr(
        pipeline,
        "plan",
        lambda *_: {"dataset": {"validation_count": 2}, "candidates": [{"name": "qwen17"}]},
    )
    monkeypatch.setattr(pipeline, "execute", lambda _, path, *args: path.mkdir())
    monkeypatch.setattr(pipeline, "decide", lambda *_: {"new_version": "v1.0.0", "retrain": False})
    monkeypatch.setattr(pipeline, "BaseInference", lambda *_: SimpleNamespace(identity="base"))
    monkeypatch.setattr(pipeline, "GpuInference", lambda *_: SimpleNamespace(identity="candidate"))
    monkeypatch.setattr(
        pipeline, "collect", lambda _, identity, *args: {"model_identity": identity}
    )

    def compare(_, base, candidates, policy):
        assert base["model_identity"] == "base"
        assert candidates[0]["model_identity"] == "candidate"
        return {"decision": "promote_local", "selected": "candidate"}

    monkeypatch.setattr(pipeline, "compare", compare)
    monkeypatch.setattr(pipeline, "summary", lambda *_: {})
    calls = []

    def package_selected(_, run, decision, *, bootstrap):
        calls.append((run, decision, bootstrap))
        return "a" * 64

    monkeypatch.setattr(pipeline, "package", package_selected)
    result = pipeline.run_pipeline(snapshot, output, root, {}, {}, "small", [0])
    assert result["decision"] == "promote_local"
    assert calls == [(output / "qwen17", output / "selection.json", True)]
    assert (
        json.loads((output / "selection.json").read_bytes())["baseline_kind"] == "unadapted_default"
    )
    assert (root / "requests").is_dir()


def test_bootstrap_package_requires_matching_selection(tmp_path):
    run = tmp_path / "run"
    adapter = run / "adapter"
    adapter.mkdir(parents=True)
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        (adapter / name).write_bytes(b"fixture")
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in adapter.iterdir()}
    report = run / "training_report.json"
    report.write_text(
        json.dumps(
            {
                "export_sha256": hashes,
                "identity": {"config": {"model_id": "fixture", "revision": "fixture"}},
                "versions": {},
            }
        ),
        encoding="utf-8",
    )
    decision = tmp_path / "selection.json"
    decision.write_text(
        json.dumps(
            {"decision": "promote_local", "selected": "wrong", "baseline_kind": "unadapted_default"}
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        package(tmp_path, run, decision, bootstrap=True)
    receipt = json.loads(decision.read_bytes())
    receipt["selected"] = hashlib.sha256(report.read_bytes()).hexdigest()
    decision.write_text(json.dumps(receipt), encoding="utf-8")
    assert len(package(tmp_path, run, decision, bootstrap=True)) == 64
