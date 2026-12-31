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
        "sources": [
            {
                "id": "test",
                "name": "Fixture",
                "url": "https://example.invalid",
                "attribution": "test",
                "license": "test",
                "redistribution_ref": "test",
            }
        ],
        "inventory": [
            {
                "id": "test-sense",
                "lemma": "fixture lemma",
                "sense": "test meaning",
                "pos": "noun",
                "source_id": "test",
            }
        ],
        "etymology": [
            {
                "entry_id": "test-sense",
                "source_id": "test",
                "locator": "test line",
                "review_ref": "test decision",
                "date_type": "attestation",
                "scope": "sense",
                "lower": 1300,
                "upper": 1300,
                "qualifier": "exact",
                "origin": None,
            }
        ],
        "attested": [
            {
                "entry_id": "test-sense",
                "source_id": "test",
                "locator": "test line",
                "review_ref": "test decision",
                "form": "fixture variant",
                "settlement": "test",
                "dialect": "Northern Csángó",
                "semantic_review": "accepted",
            }
        ],
        "synthetic": [
            {
                "entry_id": "test-sense",
                "source_id": "test",
                "locator": "test line",
                "review_ref": "test decision",
                "form": "fixture borrowing",
                "romanian": "fixture reference",
                "method": "romanian_derived",
                "status": "proposed",
            }
        ],
    }


class DashboardBuildTest(unittest.TestCase):
    def test_seed(self):
        data = snapshot()
        self.assertEqual(len(data["entries"]), 218)
        self.assertTrue(
            all(
                not r["dates"] and not r["attested"] and not r["synthetic"] for r in data["entries"]
            )
        )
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


class ResearchGateTest(unittest.TestCase):
    def test_private_and_public_rights_are_distinct(self):
        release = fixture()
        release["research_approval"] = release.pop("release_approval")
        source = release["sources"][0]
        source["research_ref"] = source.pop("redistribution_ref")
        with self.assertRaises(ValueError):
            snapshot(release)
        data = snapshot(release, private=True)
        self.assertEqual(data["mode"], "private")
        self.assertIsNone(data["release_approval"])
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                build(Path(temp) / "public", private=True)

    def test_romanian_and_confidence(self):
        release = fixture()
        release["etymology"][0]["confidence"] = "medium"
        release["romanian"] = [
            {
                "entry_id": "test-sense",
                "source_id": "test",
                "locator": "test line",
                "review_ref": "test decision",
                "form": "fixture equivalent",
                "confidence": "low",
                "evidence": "documented",
            }
        ]
        data = snapshot(release)
        entry = next(r for r in data["entries"] if r["id"] == "test-sense")
        self.assertEqual(entry["romanian"][0]["confidence"], "low")
        release["romanian"][0]["confidence"] = "invented"
        with self.assertRaises(ValueError):
            snapshot(release)


class C02AdapterTest(unittest.TestCase):
    def test_minimal_projection_and_source_qualifiers(self):
        from c02_adapter import convert_date, load_c02

        for qualifier, low, high, expected in (
            ("e.", None, 1400, ("before", None, 1401)),
            ("u.", 1400, None, ("after", 1399, None)),
            ("k.", None, None, ("approximate", 1400, 1400)),
        ):
            date = convert_date(
                {"status": "estimated", "year": 1400, "year_min": low,
                 "year_max": high, "qualifier": qualifier},
                "sense", "source", "locator",
            )
            self.assertEqual((date["qualifier"], date["lower"], date["upper"]), expected)
            self.assertEqual(date["confidence"], "unknown")

        # Match the minimal grouped projection without copying source text.
        group = {"language": "hu", "headword": "fixture", "records": [{
            "id": "r1", "homonym": None, "confidence": "unreviewed",
            "source": {"url": "https://example.invalid/entry",
                       "snapshot_url": "https://example.invalid/snapshot",
                       "sha256": "a" * 64, "license": "fixture",
                       "attribution": "fixture contributors"},
            "headword_date": {"status": "unknown"},
            "senses": [{"id": "s1", "pos": "noun", "date": None}],
        }]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.jsonl"
            path.write_text(json.dumps(group), encoding="utf-8")
            data = load_c02(path, hashlib.sha256(path.read_bytes()).hexdigest(), "fixture")
        entry = data["entries"][0]
        self.assertIn("Meaning unavailable", entry["sense"])
        self.assertEqual(entry["dates"], [])
        self.assertEqual(entry["romanian"], [])
        self.assertEqual(data["sources"][0]["url"], "https://example.invalid/snapshot")
        self.assertEqual(entry["c02"]["locator"], "https://example.invalid/entry")

    def test_grouped_private_records_and_bounds(self):
        from c02_adapter import load_c02

        source = {"sha256": "a" * 64, "license": "research only", "locator": "entry 1"}
        group = {
            "language": "hu",
            "headword": "ár",
            "records": [
                {
                    "id": "r1",
                    "homonym": 1,
                    "source": source,
                    "origin": "unknown",
                    "headword_date": {"status": "documented", "year_min": 1400, "year_max": 1450},
                    "senses": [
                        {
                            "id": "s1",
                            "gloss": "price",
                            "date": {
                                "status": "documented",
                                "year_max": 1500,
                                "confidence": "medium",
                            },
                        },
                        {"id": "s2", "gloss": "flood", "date": {"status": "unknown"}},
                        {"id": "s3", "gloss": "excluded", "quarantine_reasons": ["prose hint"]},
                    ],
                },
                {"id": "r2", "homonym": 2, "source": source, "quarantine_reasons": ["unclear"]},
            ],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.jsonl"
            path.write_text(json.dumps(group, ensure_ascii=False), encoding="utf-8")
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            data = load_c02(path, sha, "fixture authorization")
            self.assertEqual(len(data["entries"]), 2)
            self.assertEqual(data["quarantined_count"], 2)
            first, second = data["entries"]
            self.assertNotEqual(first["id"], second["id"])
            self.assertEqual(first["dates"][1]["upper"], 1501)
            self.assertEqual(first["dates"][1]["qualifier"], "before")
            self.assertEqual(len(second["dates"]), 1)
            self.assertEqual(second["dates"][0]["scope"], "headword")
            with self.assertRaises(ValueError):
                load_c02(path, "wrong", "fixture authorization")


if __name__ == "__main__":
    unittest.main()
