"""Synthetic-only tests for private review import and model-facing normalization."""

import json
import unittest
from unittest.mock import patch

from csango_llm.data.processing.pairs import assess
from csango_llm.data.processing.review_import import digest, import_reviews


def fixture():
    rows = [
        {"candidate_id": "a", "split": "train", "status": "machine_reviewed",
         "draft": {"hu": "Synthetic one."}},
        {"candidate_id": "b", "split": "train", "status": "rejected", "draft": {}},
        {"candidate_id": "c", "split": "train", "status": "machine_reviewed",
         "draft": {"hu": "Synthetic two."}},
    ]
    raw = ("\n".join(json.dumps(row) for row in rows) + "\n").encode()
    mapped = {
        "drafts_sha256": digest(raw), "reviewer_code": "owner", "review_type": "owner_chat",
        "independent_validation": False,
        "mapping": "viewer_filtered_file_order_verified_by_accepted_text",
        "entries": [
            {"candidate_id": "a", "ordinal": 1, "decision": "accepted",
             "hungarian": "Synthetic one!"},
            {"candidate_id": "c", "ordinal": 2, "decision": "rejected",
             "hungarian": "Synthetic correction."},
        ],
    }
    return raw, mapped


class ReviewImportTests(unittest.TestCase):
    def test_import_keeps_owner_and_independent_review_distinct(self):
        raw, mapped = fixture()
        result = import_reviews(raw, mapped, digest(raw))
        self.assertEqual([r["candidate_id"] for r in result], ["a", "c"])
        self.assertTrue(all(not r["linguistically_reviewed"] for r in result))
        self.assertTrue(all(not r["independently_validated"] for r in result))
        self.assertEqual(result[1]["decision"], "rejected")

    def test_rejects_hash_order_anchor_and_provenance_mismatches(self):
        for field in ("hash", "order", "anchor", "provenance", "no_anchors"):
            raw, mapped = fixture()
            expected = digest(raw)
            if field == "hash":
                expected = "wrong"
            elif field == "order":
                mapped["entries"][1]["candidate_id"] = "b"
            elif field == "anchor":
                mapped["entries"][0]["hungarian"] = "Different."
            elif field == "provenance":
                mapped["independent_validation"] = True
            else:
                mapped["entries"][0]["decision"] = "uncertain"
            with self.subTest(field=field), self.assertRaises(ValueError):
                import_reviews(raw, mapped, expected)

    def test_model_input_respects_verified_editorial_convention(self):
        row = {"source_id": "moma", "cs_raw": "MOCK [editorial]", "cs_text": "MOCK [editorial]",
               "settlement": "fixture"}
        with patch("csango_llm.data.processing.pairs.complete", side_effect=[
            {"hu": "Synthetic.", "ambiguous": False},
            {"fidelity": "pass", "completeness": "pass", "dialect": "pass"},
        ]) as complete:
            result = assess(row, 1, moma_editorial_brackets=True)
        self.assertEqual(result["status"], "machine_reviewed")
        self.assertNotIn("editorial", complete.call_args_list[0].args[1])
        self.assertEqual(row["cs_raw"], "MOCK [editorial]")
        with patch("csango_llm.data.processing.pairs.complete") as complete:
            self.assertEqual(assess(row, 1)["reason"], "unverified_brackets")
            complete.assert_not_called()
        row["source_id"] = "unknown"
        with patch("csango_llm.data.processing.pairs.complete") as complete:
            self.assertEqual(
                assess(row, 1, moma_editorial_brackets=True)["reason"], "unverified_brackets"
            )
            complete.assert_not_called()

    def test_rejects_unverified_hungarian_brackets(self):
        row = {"source_id": "fixture", "cs_text": "MOCK", "settlement": "fixture"}
        with patch("csango_llm.data.processing.pairs.complete", return_value={
            "hu": "Synthetic [addition]", "ambiguous": False,
        }):
            self.assertEqual(assess(row, 1)["reason"], "unverified_brackets")
