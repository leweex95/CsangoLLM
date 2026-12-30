"""Synthetic private Kaggle promotion bridge tests."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csango_llm.deployment.local import sha
from csango_llm.orchestration.runner import MODELS
from csango_llm.selection.kaggle_promotion import PROTOCOL, promote
from csango_llm.selection.promotion import digest


class KagglePromotionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.job = self.root / "job"
        self.job.mkdir()
        (self.job / "dataset").mkdir()
        self.rows = [
            {"id": "a", "group_id": "ga", "hu": "fixture a", "cs_text": "target alpha"},
            {"id": "b", "group_id": "gb", "hu": "fixture b", "cs_text": "target beta"},
        ]
        self.train = [{"hu": "fixture train", "cs_text": "target train"}]
        self.data = {"manifest_sha256": "a" * 64}
        self.policy = {"minimum_gain": 1, "bootstrap": 100, "seed": 42}
        for name, rows in (("train", self.train), ("validation", self.rows)):
            (self.job / "dataset" / (name + ".jsonl")).write_text(
                "".join(json.dumps({k: r[k] for k in ("hu", "cs_text")}) + "\n" for r in rows),
                encoding="utf-8",
            )
        hashes = {s: sha(self.job / "dataset" / (s + ".jsonl"))
                  for s in ("train", "validation")}
        self.write(self.job / "hashes.json", hashes)
        self.write(self.job / "selection-config.json", {
            "schema_version": 1, "models": ["qwen17"], "manifest_sha256": "a" * 64,
            "policy_sha256": digest(self.policy), "protocol": PROTOCOL,
        })
        folder = self.job / "outputs" / "qwen17"
        (folder / "adapter").mkdir(parents=True)
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            (folder / "adapter" / name).write_bytes(b"fixture")
        model, revision = MODELS["qwen17"]
        self.write(folder / "report.json", {
            "kind": "private_paired_diagnostic", "model": model, "revision": revision,
            "validation_count": 2, "gpu": "fixture",
        })
        self.write(folder / "selection.json", {
            "schema_version": 1, "model": model, "revision": revision,
            "train_sha256": hashes["train"], "validation_sha256": hashes["validation"],
            "report_sha256": sha(folder / "report.json"),
            "adapter_files": {p.name: sha(p) for p in (folder / "adapter").iterdir()},
            "records": [{"output": r["cs_text"], "failed": False, "latency_ms": 1}
                        for r in self.rows],
            "baseline_records": [{"output": "zzzz", "failed": False, "latency_ms": 2}
                                 for _ in self.rows],
        })

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def invoke(self):
        loaded = (self.train, self.rows, self.data)
        with patch("csango_llm.selection.kaggle_promotion.load", return_value=loaded), patch(
            "csango_llm.selection.promotion.load", return_value=loaded
        ):
            return promote(self.root / "snapshot", self.job, self.root, self.policy)

    def test_selected_candidate_uses_existing_package_and_queue(self):
        result = self.invoke()
        self.assertEqual(result["decision"], "promote_local")
        self.assertTrue((self.root / "releases" / result["release"] / "manifest.json").is_file())
        self.assertTrue((self.root / "requests" / result["request"]).is_file())
        self.assertFalse((self.root / "champion.json").exists())

    def test_tampered_staging_rejected(self):
        (self.job / "dataset" / "validation.jsonl").write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.invoke()

    def test_policy_change_rejected(self):
        self.policy["minimum_gain"] = 0
        with self.assertRaises(ValueError):
            self.invoke()

    def test_adapter_tampering_rejected(self):
        path = self.job / "outputs" / "qwen17" / "adapter" / "adapter_model.safetensors"
        path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.invoke()


if __name__ == "__main__":
    unittest.main()
