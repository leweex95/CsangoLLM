import unittest

from audit_extension import audit, fingerprint, shingles


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.baseline = [{"id": "t1", "group_id": "g1", "source_id": "s1",
                          "fingerprints": [fingerprint("régi mondat")],
                          "shingles": sorted(shingles("régi hosszú mondat"))}]
        self.receipt = {"kind": "nonsealed_fingerprint_inventory", "complete": True,
                        "sha256": "fixture", "covered": ["train", "validation", "quarantine"]}

    def row(self, id="c1", hu="új mondat", cs="más alak"):
        return {"id": id, "group_id": "g2", "source_id": "s2", "hu": hu, "cs_text": cs,
                "fingerprints": [fingerprint(hu), fingerprint(cs)], "unit": "sentence",
                "translation_review": "independently_reviewed",
                "evaluation_permission": "allowed", "permission_evidence": "receipt",
                "independence_evidence": "review"}

    def test_multiple_records_same_group(self):
        good, bad = audit([self.row(), self.row("c2", "harmadik", "negyedik")],
                          self.baseline, self.receipt)
        self.assertEqual(len(good), 2)
        self.assertFalse(bad)

    def test_overlap_and_unreviewed(self):
        row = self.row(hu="régi mondat")
        row.update(group_id="g1", translation_review="author_gloss_only")
        good, bad = audit([row], self.baseline, self.receipt)
        self.assertFalse(good)
        self.assertTrue({"group_overlap", "exact_overlap", "translation_unreviewed"}
                        <= set(bad[0]["reasons"]))

    def test_missing_inventory_and_tampered_fingerprint(self):
        with self.assertRaises(ValueError):
            audit([self.row()], [], self.receipt)
        row = self.row()
        row["fingerprints"] = ["0" * 64]
        self.assertFalse(audit([row], self.baseline, self.receipt)[0])

    def test_near_overlap(self):
        row = self.row(hu="régi hosszú mondat folytatás")
        rejected = audit([row], self.baseline, self.receipt)[1]
        self.assertIn("near_overlap_review", rejected[0]["reasons"])


if __name__ == "__main__":
    unittest.main()
