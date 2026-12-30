"""Synthetic checks for CPU research helpers, without loading a model."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from csango_llm.evaluation.cpu_proxy import metrics
from csango_llm.inference.cpu_adapter import verify_files


class CpuResearchToolsTest(unittest.TestCase):
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.txt").write_bytes(b"fixture")
            verify_files(root, {"model.txt": hashlib.sha256(b"fixture").hexdigest()})
            for inventory in ({}, {"../model.txt": "bad"}, {"model.txt": "bad"}):
                with self.assertRaises(ValueError):
                    verify_files(root, inventory)

    def test_metrics(self):
        scores = metrics(["alma"], ["alma"])
        self.assertAlmostEqual(scores["chrF++"], 100)
        self.assertEqual(scores["TER"], 0)
        self.assertEqual(scores["lexical_f1"], 1)


if __name__ == "__main__":
    unittest.main()
