import hashlib
import json

import pytest

from deploy.console import prelabels_view


def test_prelabels_view_exposes_validation_only(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    folder = tmp_path / "CsangoLLM/private-data/source"
    for split in ("validation", "test"):
        directory = folder / (split + "-prelabels-v1")
        directory.mkdir(parents=True)
        row = {"id": split, "split": split, "source": "fixture", "translation": "sample",
               "uncertain": True}
        raw = (json.dumps(row) + "\n").encode()
        (directory / "prelabels.jsonl").write_bytes(raw)
        (directory / "receipt.json").write_text(json.dumps({
            "count": 1, "nonempty": 1, "uncertain": 1, "status": "pending_review",
            "sha256": hashlib.sha256(raw).hexdigest(),
        }))
    result = prelabels_view({"snapshot": str(folder / "snapshot")})
    assert len(result["validation"]["entries"]) == 1
    assert "entries" not in result["test"]
    with pytest.raises(ValueError):
        prelabels_view({"snapshot": str(tmp_path / "outside")})
    (folder / "validation-prelabels-v1/prelabels.jsonl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        prelabels_view({"snapshot": str(folder / "snapshot")})
