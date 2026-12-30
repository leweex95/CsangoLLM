import io
import json

import pytest

from csango_llm.deployment import diagnostics


def test_inventory_requires_adapter_and_changes_with_weights(tmp_path):
    with pytest.raises(ValueError, match="incomplete"):
        diagnostics.inventory(tmp_path)
    (tmp_path / "adapter_config.json").write_text("{}", encoding="utf-8")
    weights = tmp_path / "adapter_model.safetensors"
    weights.write_bytes(b"first fixture")
    first = diagnostics.inventory(tmp_path)
    weights.write_bytes(b"second fixture")
    assert diagnostics.inventory(tmp_path) != first


def test_listing_uses_only_public_status_fields(monkeypatch):
    payload = {
        "model_versions": [
            {
                "version": "1",
                "tags": [
                    {"key": "base_model", "value": "fixture"},
                    {"key": "other", "value": "ignored"},
                ],
            }
        ]
    }
    monkeypatch.setattr(
        diagnostics.urllib.request,
        "urlopen",
        lambda *a, **kw: io.BytesIO(json.dumps(payload).encode()),
    )
    assert diagnostics.listing() == [
        {"version": "1", "model": "fixture", "status": "diagnostic_unvalidated"}
    ]
