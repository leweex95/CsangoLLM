import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from csango_llm.dataset_usage import summarize


class UsageTest(unittest.TestCase):
    def test_usage_receipts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = b'{"split":"train"}\n'
            sha = hashlib.sha256(data).hexdigest()
            (root / "train.jsonl").write_bytes(data)
            (root / "manifest.json").write_text(json.dumps({
                "kind": "private_weak_research", "train_sha256": sha,
            }), encoding="utf-8")
            (root / "report.json").write_text(json.dumps({
                "kind": "exploratory_cpu_lora", "dataset_sha256": sha,
                "dataset_count": 1, "steps": 1,
            }), encoding="utf-8")
            proxy = root / "proxy.json"
            evaluation = {"evaluation": "synthetic_source_proxy", "test_accessed": False,
                          "validation_groups": 1,
                          "reports": [{"sample_count": 2, "split": "validation"}]}
            proxy.write_text(json.dumps(evaluation), encoding="utf-8")
            self.assertEqual(summarize(root, root, proxy)["train_consumed"], 1)
            evaluation["test_accessed"] = True
            proxy.write_text(json.dumps(evaluation), encoding="utf-8")
            with self.assertRaises(ValueError):
                summarize(root, root, proxy)
