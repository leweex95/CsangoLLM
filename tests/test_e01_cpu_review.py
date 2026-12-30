"""Offline tests using synthetic outputs for the public E01 prompts."""

import json
import tempfile
import unittest
from pathlib import Path

from docs.models import compare_cpu, hu_eval, review_cpu


class ReviewTests(unittest.TestCase):
    def test_review_requires_complete_unchanged_worksheet(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / "run"
            run.mkdir()
            config = {
                "model_sha256": compare_cpu.MODELS,
                "runtime_sha256": compare_cpu.RUNTIME_SHA,
                "cases_sha256": compare_cpu.CASES_SHA,
                "settings": compare_cpu.SETTINGS,
            }
            (run / "run-config.json").write_text(json.dumps(config), encoding="utf-8")
            for name in review_cpu.NAMES:
                rows = [
                    {"case": i, "category": category, "output": "", "passed": False}
                    for i, (category, _, _) in enumerate(hu_eval.CASES, 1)
                ]
                (run / f"{name}.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
                )
                path = run / f"{name}.jsonl"
                counts = {category: 0 for category, _, _ in hu_eval.CASES}
                (run / f"{name}.done.json").write_text(json.dumps({
                    "sha256": compare_cpu.sha(path), "model_sha256": compare_cpu.MODELS[name],
                    "counts": counts,
                }), encoding="utf-8")
            review = Path(temp) / "review"
            review_cpu.prepare(run, review)
            with self.assertRaisesRegex(ValueError, "decisions"):
                review_cpu.score(run, review)
            path = review / "worksheet.json"
            sheet = json.loads(path.read_text(encoding="utf-8"))
            for case in sheet["cases"]:
                for slot in case["slots"].values():
                    slot.update(decision="fail", reason="meaning")
            path.write_text(json.dumps(sheet), encoding="utf-8")
            self.assertEqual(review_cpu.score(run, review)["paired"], {"neither_pass": 30})
            sheet["cases"][0]["slots"]["A"]["output"] = "changed"
            path.write_text(json.dumps(sheet), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "output changed"):
                review_cpu.score(run, review)


if __name__ == "__main__":
    unittest.main()
