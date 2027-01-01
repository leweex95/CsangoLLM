import json

import pytest

from csango_llm.selection.matched_qwen4 import (
    MODEL,
    REVISION,
    load_private,
    sha256,
    summarize,
    verify_base,
)


def test_base_inventory_rejects_modified_file(tmp_path):
    files = {}
    for name in ("config.json", "tokenizer_config.json", "tokenizer.json",
                 "model.safetensors.index.json", "model.safetensors"):
        (tmp_path / name).write_bytes(b"fixture")
        files[name] = {"size": 7, "sha256": sha256(tmp_path / name)}
    inventory = {"model_id": MODEL, "revision": REVISION, "files": files}
    verify_base(tmp_path, inventory)
    (tmp_path / "config.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        verify_base(tmp_path, inventory)


def test_private_run_rejects_unpaired_data_and_adapter(tmp_path):
    data, run = tmp_path / "data", tmp_path / "run"
    data.mkdir()
    (run / "adapter").mkdir(parents=True)
    (data / "validation.jsonl").write_text('{"hu":"a","cs_text":"b"}\n')
    (run / "report.json").write_text(json.dumps({"model": MODEL, "revision": REVISION}))
    (run / "adapter" / "adapter_config.json").write_text(json.dumps({
        "base_model_name_or_path": MODEL,
    }))
    (run / "adapter" / "adapter_model.safetensors").write_bytes(b"fixture")
    saved = {
        "model": MODEL, "revision": REVISION,
        "validation_sha256": sha256(data / "validation.jsonl"),
        "report_sha256": sha256(run / "report.json"),
        "adapter_files": {p.name: sha256(p) for p in (run / "adapter").iterdir()},
    }
    (run / "selection.json").write_text(json.dumps(saved))
    rows, _ = load_private(data, run)
    assert rows == [{"hu": "a", "cs_text": "b"}]
    (data / "validation.jsonl").write_text("different")
    with pytest.raises(ValueError, match="validation checksum"):
        load_private(data, run)
    saved["validation_sha256"] = sha256(data / "validation.jsonl")
    (run / "selection.json").write_text(json.dumps(saved))
    (run / "adapter" / "adapter_model.safetensors").write_bytes(b"changed")
    with pytest.raises(ValueError, match="adapter checksum"):
        load_private(data, run)


def test_metrics_include_failures_and_require_pairing():
    rows = [{"cs_text": "hello"}, {"cs_text": "world"}]
    records = [{"output": "hello", "failed": False, "latency_ms": 10},
               {"output": "world", "failed": True, "latency_ms": 20}]
    result = summarize(rows, records)
    assert result["failures"] == 1
    assert result["mean_latency_ms"] == 15
    with pytest.raises(ValueError, match="unpaired"):
        summarize(rows, records[:1])
