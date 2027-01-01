import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from csango_llm.api.service import Service
from csango_llm.inference.real import RealProvider, RuntimeConfig


def fixture(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    files = {"config.json": "{}", "tokenizer_config.json": "{}",
             "model.safetensors": "artificial fixture"}
    for name, value in files.items():
        (base / name).write_text(value, encoding="utf-8")
    hashes = {name: hashlib.sha256(value.encode()).hexdigest() for name, value in files.items()}
    selection = tmp_path / "selection.json"
    selection.write_text(json.dumps({"primary": {"model_id": "fixture",
                                                 "revision": "a" * 40}}))
    manifest = tmp_path / "runtime.json"
    manifest.write_text(json.dumps({"model_id": "fixture", "revision": "a" * 40,
                                    "base_dir": "base", "base_files": hashes}))
    return manifest, selection, base


def test_lazy_single_load_and_api(tmp_path):
    manifest, selection, _ = fixture(tmp_path)
    config = RuntimeConfig.from_manifest(manifest, selection)
    loads = []

    class Backend:
        def translate(self, text):
            return "Și á Ő"

    def factory(config):
        loads.append(config)
        return Backend()

    provider = RealProvider(config, factory)
    assert not provider.available()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(provider.translate, ["Szia"] * 4)) == ["Și á Ő"] * 4
    assert len(loads) == 1 and provider.available()
    service = Service(provider)
    try:
        status, response = service.translate({"text": "Szia"})
        assert status == 200 and response["translation"] == "Și á Ő"
        assert response["model_version"] == "a" * 40
    finally:
        service.close()
    with pytest.raises(ValueError):
        provider.translate("Szia", "different")


def test_checksum_and_identity_failures(tmp_path):
    manifest, selection, base = fixture(tmp_path)
    config = RuntimeConfig.from_manifest(manifest, selection)
    (base / "model.safetensors").write_text("corrupt", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        config.verify()
    doc = json.loads(manifest.read_text())
    doc["revision"] = "b" * 40
    manifest.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="E01"):
        RuntimeConfig.from_manifest(manifest, selection)
    doc["revision"] = "a" * 40
    doc["base_dir"] = "../base"
    manifest.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="directory"):
        RuntimeConfig.from_manifest(manifest, selection)


def test_adapter_identity_and_inventory(tmp_path):
    manifest, selection, _ = fixture(tmp_path)
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    contents = {"adapter_config.json": '{"base_model_name_or_path":"wrong"}',
                "adapter_model.safetensors": "fixture"}
    for name, value in contents.items():
        (adapter / name).write_text(value, encoding="utf-8")
    doc = json.loads(manifest.read_text())
    doc.update(adapter_dir="adapter", adapter_files={
        name: hashlib.sha256(value.encode()).hexdigest() for name, value in contents.items()
    })
    manifest.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="base model mismatch"):
        RuntimeConfig.from_manifest(manifest, selection).verify()


def test_fallback_slot_requires_matching_identity(tmp_path):
    manifest, selection, _ = fixture(tmp_path)
    slots = json.loads(selection.read_text())
    slots["fallback"] = slots["primary"]
    slots["primary"] = {"model_id": "other", "revision": "b" * 40}
    selection.write_text(json.dumps(slots))
    with pytest.raises(ValueError, match="E01"):
        RuntimeConfig.from_manifest(manifest, selection)
    assert RuntimeConfig.from_manifest(manifest, selection, "fallback").model_id == "fixture"
    with pytest.raises(ValueError, match="slot"):
        RuntimeConfig.from_manifest(manifest, selection, "unknown")
