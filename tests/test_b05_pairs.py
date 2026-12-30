"""Artificial tests for B05 sampling and review decisions."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csango_llm.data.processing.pairs import (
    VILLAGES,
    assess,
    file_sha,
    sample,
    summarize,
    training_rows,
)


class PairTests(unittest.TestCase):
    def test_summary_checks_target_integrity(self):
        row = {"id": "fixture", "cs_raw": "MOCK_Ā", "cs_text": "MOCK_Ā",
               "record_id": "record", "group_id": "group", "lineage": [],
               "settlement": VILLAGES[0]}
        entry = {**row, "candidate_id": row["id"], "split": "train", "status": "rejected",
                 "reason": "ambiguous_translation", "linguistically_reviewed": False}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config.json").write_text("{}")
            path = root / "drafts.jsonl"
            path.write_text(json.dumps(entry) + "\n")
            report = summarize(root, [row])
            self.assertEqual(report["provenance_matches"], 1)
            self.assertEqual(report["independently_validated"], 0)
            entry["cs_raw"] = "changed"
            path.write_text(json.dumps(entry) + "\n")
            with self.assertRaises(ValueError):
                summarize(root, [row])

    def test_stratified_deterministic_sample(self):
        rows = [{"id": f"fixture:{v}:{i}", "settlement": v, "split": "train"}
                for v, count in zip(VILLAGES, (297, 162, 143), strict=True)
                for i in range(count)]
        selected = sample(rows)
        self.assertEqual(selected, sample(list(reversed(rows))))
        self.assertEqual([sum(r["settlement"] == v for r in selected) for v in VILLAGES],
                         [25, 13, 12])
        self.assertEqual(len({r["id"] for r in selected}), 50)

    def test_training_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "train").mkdir()
            path = root / "train/candidates.jsonl"
            data = {"id": "fixture", "split": "test", "settlement": VILLAGES[0]}
            path.write_text(json.dumps(data))
            manifest = {"mode": "research", "sha256": {"train/candidates.jsonl": file_sha(path)}}
            (root / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                training_rows(root, file_sha(root / "manifest.json"))
            with self.assertRaises(ValueError):
                training_rows(root, "wrong")

    def test_review_is_not_independent_validation(self):
        row = {"cs_raw": "MOCK_Ā", "cs_text": "MOCK_Ā", "settlement": VILLAGES[0]}
        with patch("csango_llm.data.processing.pairs.complete", side_effect=[
            {"hu": "MOCK_HU", "ambiguous": False},
            {"fidelity": "pass", "completeness": "pass", "dialect": "uncertain"},
        ]):
            result = assess(row, 1)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["reason"], "review_uncertain")
        self.assertEqual(row["cs_raw"], "MOCK_Ā")
        with patch("csango_llm.data.processing.pairs.complete", return_value={
            "hu": "", "ambiguous": True,
        }):
            self.assertEqual(assess(row, 1)["reason"], "ambiguous_translation")
