import json
import unittest

from csango_llm.data.processing.v1_research import sha
from csango_llm.drift.decision import decide, js, village_metadata


def snapshot(version, texts):
    rows = [
        {"id": str(i), "split": "train", "cs_text": text, "hu": "fixture"}
        for i, text in enumerate(texts)
    ]
    data = "".join(json.dumps(r) + "\n" for r in rows).encode()
    manifest = json.dumps(
        {"kind": "private_weak_research", "version": version, "sha256": {"train": sha(data)}}
    ).encode()
    return manifest, data


class DriftTest(unittest.TestCase):
    def test_no_change_and_small_sample(self):
        old = snapshot("v1.0.0", ["alma"])
        result = decide(old, snapshot("v1.0.1", ["körte"]))
        self.assertFalse(result["retrain"])
        self.assertEqual(result["counts"]["changed"], 1)
        self.assertFalse(result["test_accessed"])

    def test_additions_and_shift(self):
        old = snapshot("v1.0.0", ["aaaa"] * 3)
        new = snapshot("v1.1.0", ["bbbb"] * 5)
        result = decide(old, new, min_samples=3, min_new=2, min_changes=10)
        self.assertTrue(result["retrain"])
        self.assertIn("new_pairs", result["reasons"])
        self.assertIn("character_trigram_shift", result["reasons"])

    def test_rejects_bad_hash_or_test(self):
        old = snapshot("v1.0.0", ["alma"])
        with self.assertRaises(ValueError):
            decide(old, (old[0], old[1] + b" "))
        manifest, data = old
        rows = [json.loads(data)]
        rows[0]["split"] = "test"
        bad = json.dumps(rows[0]).encode()
        receipt = json.loads(manifest)
        receipt["sha256"]["train"] = sha(bad)
        with self.assertRaises(ValueError):
            decide(old, (json.dumps(receipt).encode(), bad))
        with self.assertRaises(ValueError):
            village_metadata(manifest, b"bad")

    def test_js_empty(self):
        from collections import Counter

        self.assertIsNone(js(Counter(), Counter(a=1)))
