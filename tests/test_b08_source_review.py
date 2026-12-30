"""Synthetic-only tests for the offline source review."""

import json

import pytest

from csango_llm.data.release.authentic import SOURCE_CHECKS, sha
from csango_llm.data.release.source_review import convert, page, private, project


def fixture():
    pair = {"candidate_id": "fixture", "split": "train", "status": "owner_provisional",
            "independently_validated": False, "release_approved": False,
            "source_id": "fixture", "source_locator": "https://example.test/fixture",
            "cs_raw": "MOCK </script>", "cs_text": "MOCK </script>",
            "cs_model_text": "MOCK </script>", "hu_text": "Synthetic", "settlement": "fixture"}
    raw = (json.dumps(pair) + "\n").encode()
    row = project(raw, sha(raw))[0]
    decision = {"id": row["id"], "sha256": row["sha256"], "status": "unreviewed",
                "checks": dict.fromkeys(SOURCE_CHECKS, False)}
    review = {"batch_sha256": sha(raw), "review_type": "owner_local",
              "independently_validated": False, "decisions": [decision]}
    return raw, review


def test_explicit_checks_and_nonindependent_provenance():
    raw, review = fixture()
    assert convert(raw, sha(raw), review) == {}
    decision = review["decisions"][0]
    decision["status"] = "accepted"
    with pytest.raises(ValueError, match="every check"):
        convert(raw, sha(raw), review)
    decision["checks"] = dict.fromkeys(SOURCE_CHECKS, True)
    result = convert(raw, sha(raw), review)["fixture"]
    assert result["review_type"] == "owner_local"
    assert result["independently_validated"] is False
    decision["sha256"] = "wrong"
    with pytest.raises(ValueError, match="decision"):
        convert(raw, sha(raw), review)


def test_page_escapes_payload_and_has_fallback():
    raw, _ = fixture()
    html = page(raw, sha(raw))
    assert "MOCK </script>" not in html
    assert "\\u003c/script>" in html
    assert "Download review JSON" in html
    assert "Copy review JSON" in html
    assert "default-src 'none'" in html
    with pytest.raises(ValueError, match="checksum"):
        page(raw, "wrong")


def test_private_storage_only(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert private(tmp_path / "CsangoLLM/private-data/review.json").is_relative_to(tmp_path)
    with pytest.raises(ValueError):
        private(tmp_path / "public.json")
