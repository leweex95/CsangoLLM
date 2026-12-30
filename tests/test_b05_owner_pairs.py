"""Synthetic-only tests for provisional owner pair assembly."""

import json
import unittest

from csango_llm.data.processing.owner_pairs import assemble
from csango_llm.data.processing.review_import import digest, import_reviews


def fixture():
    rows = []
    for i in range(3):
        rows.append({
            "candidate_id": str(i), "record_id": f"record-{i}", "group_id": f"group-{i}",
            "split": "train", "settlement": "fixture", "source_id": "moma",
            "source_locator": "fixture", "rights_ref": "unverified", "lineage": [],
            "cs_raw": "MOCK [addition]", "cs_text": "MOCK [addition]",
            "target_origin": "attested", "source_origin": "synthetic", "method": "fixture",
            "status": "machine_reviewed", "draft": {"hu": f"Synthetic {i}."},
        })
    drafts = ("\n".join(json.dumps(row) for row in rows) + "\n").encode()
    mapped = {
        "drafts_sha256": digest(drafts), "reviewer_code": "owner", "review_type": "owner_chat",
        "independent_validation": False,
        "mapping": "viewer_filtered_file_order_verified_by_accepted_text",
        "entries": [
            {"candidate_id": "0", "ordinal": 1, "decision": "accepted",
             "hungarian": "Synthetic 0!"},
            {"candidate_id": "1", "ordinal": 2, "decision": "rejected",
             "hungarian": "Corrected synthetic 1."},
            {"candidate_id": "2", "ordinal": 3, "decision": "uncertain",
             "hungarian": "Uncertain synthetic 2."},
        ],
    }
    reviews = json.dumps(import_reviews(drafts, mapped, digest(drafts))).encode()
    return drafts, reviews


class OwnerPairsTests(unittest.TestCase):
    def test_provisional_assembly_and_explicit_opt_in(self):
        drafts, reviews = fixture()
        pairs, report = assemble(drafts, reviews, digest(drafts), digest(reviews))
        self.assertEqual(pairs, [])
        self.assertEqual(report["excluded"]["unverified_brackets"], 2)
        pairs, report = assemble(drafts, reviews, digest(drafts), digest(reviews),
                                 moma_editorial_brackets=True)
        self.assertEqual(len(pairs), 2)
        self.assertEqual(pairs[0]["cs_model_text"], "MOCK")
        self.assertEqual(pairs[0]["cs_raw"], "MOCK [addition]")
        self.assertEqual(pairs[1]["owner_decision"], "rejected")
        self.assertEqual(pairs[1]["hu_text"], "Corrected synthetic 1.")
        self.assertFalse(pairs[1]["release_approved"])
        self.assertFalse(pairs[1]["independently_validated"])
        self.assertEqual(report["excluded"], {"uncertain": 1})

    def test_rejects_mismatched_hash_and_original(self):
        drafts, reviews = fixture()
        with self.assertRaises(ValueError):
            assemble(drafts, reviews, "wrong", digest(reviews))
        altered = json.loads(reviews)
        altered[0]["original_hungarian_sha256"] = "wrong"
        reviews = json.dumps(altered).encode()
        with self.assertRaises(ValueError):
            assemble(drafts, reviews, digest(drafts), digest(reviews))

    def test_unknown_source_cannot_strip_brackets(self):
        drafts, reviews = fixture()
        drafts = drafts.replace(b'"source_id": "moma"', b'"source_id": "unknown"')
        decisions = json.loads(reviews)
        for decision in decisions:
            decision["drafts_sha256"] = digest(drafts)
        reviews = json.dumps(decisions).encode()
        pairs, report = assemble(drafts, reviews, digest(drafts), digest(reviews),
                                 moma_editorial_brackets=True)
        self.assertEqual(pairs, [])
        self.assertEqual(report["excluded"]["unverified_brackets"], 2)
