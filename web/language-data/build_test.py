"""Standard-library checks; intentionally no private data or source acquisition."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from build import build, snapshot


def fixture():
    """Artificial records exercise the release contract without representing real data."""
    return {
        "schema_version": 1,
        "release_approval": "test fixture only",
        "inventory_scope": "artificial fixture",
        "sources": [{
            "id": "test", "name": "Fixture", "url": "https://example.invalid",
            "attribution": "test", "license": "test", "redistribution_ref": "test",
        }],
        "inventory": [{
            "id": "test-sense", "lemma": "fixture lemma", "sense": "test meaning",
            "pos": "noun", "source_id": "test",
        }],
        "etymology": [{
            "entry_id": "test-sense", "source_id": "test", "locator": "test line",
            "review_ref": "test decision", "date_type": "attestation", "scope": "sense",
            "lower": 1300, "upper": 1300, "qualifier": "exact", "origin": None,
        }],
        "attested": [{
            "entry_id": "test-sense", "source_id": "test", "locator": "test line",
            "review_ref": "test decision", "form": "fixture variant", "settlement": "test",
            "dialect": "Northern Csángó", "semantic_review": "accepted",
        }],
        "synthetic": [{
            "entry_id": "test-sense", "source_id": "test", "locator": "test line",
            "review_ref": "test decision", "form": "fixture borrowing",
            "romanian": "fixture reference", "method": "romanian_derived", "status": "proposed",
        }],
    }


class DashboardBuildTest(unittest.TestCase):
    def test_seed(self):
        data = snapshot()
        self.assertEqual(len(data["entries"]), 218)
        self.assertTrue(all(not r["dates"] and not r["attested"] and not r["synthetic"]
                            for r in data["entries"]))
        self.assertIsNone(data["release_approval"])

    def test_explicit_sense_join_and_coexistence(self):
        data = snapshot(fixture())
        entry = next(r for r in data["entries"] if r["id"] == "test-sense")
        self.assertEqual(len(entry["dates"]), 1)
        self.assertEqual(len(entry["attested"]), 1)
        self.assertEqual(len(entry["synthetic"]), 1)
        self.assertEqual(len(data["entries"]), 219)

    def test_block_invalid_release(self):
        for section, key, value in (
            ("sources", "redistribution_ref", ""),
            ("etymology", "qualifier", "unknown"),
            ("attested", "semantic_review", "uncertain"),
            ("attested", "dialect", "unknown"),
            ("attested", "entry_id", "not-known"),
            ("synthetic", "status", "attested"),
            ("synthetic", "source_id", "not-known"),
        ):
            with self.subTest(section=section, key=key):
                release = fixture()
                release[section][0][key] = value
                with self.assertRaises(ValueError):
                    snapshot(release)

    def test_build_and_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            out = path / "dist"
            release = path / "test.json"
            release.write_text(json.dumps(fixture()))
            with self.assertRaises(ValueError):
                build(out, release, "wrong")
            self.assertFalse(out.exists())
            build(out, release, hashlib.sha256(release.read_bytes()).hexdigest())
            self.assertEqual(len(json.loads((out / "snapshot.json").read_text())["entries"]), 219)
            self.assertTrue((out / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
