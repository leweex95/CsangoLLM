"""Synthetic tests for restoring the offline B08 review page."""

import json

import pytest

from csango_llm.data.release.authentic import SOURCE_CHECKS, sha
from csango_llm.data.release.source_review import page, project


def fixture():
    pair = {"candidate_id": "fixture", "split": "train", "status": "owner_provisional",
            "independently_validated": False, "release_approved": False,
            "source_id": "fixture", "source_locator": "https://example.test/fixture",
            "cs_raw": "Synthetic </script>", "cs_text": "Synthetic </script>",
            "cs_model_text": "Synthetic </script>", "hu_text": "Example", "settlement": "fixture"}
    raw = (json.dumps(pair) + "\n").encode()
    row = project(raw, sha(raw))[0]
    review = {"batch_sha256": sha(raw), "review_type": "owner_local",
              "independently_validated": False, "decisions": [
                  {"id": row["id"], "sha256": row["sha256"], "status": "accepted",
                   "checks": dict.fromkeys(SOURCE_CHECKS, True)}]}
    return raw, review


def test_restore_validated_review():
    raw, review = fixture()
    html = page(raw, sha(raw), review)
    assert '"status": "accepted"' in html
    assert "Synthetic </script>" not in html
    assert '"decisions": null' in page(raw, sha(raw))


def test_restore_rejects_mismatched_batch_and_incomplete_checks():
    raw, review = fixture()
    review["batch_sha256"] = "wrong"
    with pytest.raises(ValueError, match="provenance"):
        page(raw, sha(raw), review)
    review["batch_sha256"] = sha(raw)
    review["decisions"][0]["checks"]["language"] = False
    with pytest.raises(ValueError, match="every check"):
        page(raw, sha(raw), review)
