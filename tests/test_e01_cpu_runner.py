"""Synthetic, offline checks for the CPU comparison runner."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from docs.models import compare_cpu


class ComparisonTests(unittest.TestCase):
    def test_request_settings(self):
        response = {"choices": [{"message": {"content": "minta"}}]}
        with patch.object(compare_cpu, "request", return_value=response) as request:
            text, _ = compare_cpu.generate(1234, "synthetic", 45, 10)
        self.assertEqual(text, "minta")
        payload = request.call_args.args[3]
        self.assertEqual(payload["seed"], 45)
        self.assertEqual(payload["max_tokens"], 128)
        self.assertEqual(payload["top_p"], 0.8)

    def test_sequential_model_cleanup(self):
        process = Mock()
        process.poll.return_value = None
        with tempfile.TemporaryDirectory() as output:
            with (
                patch.object(compare_cpu, "start_server", return_value=process),
                patch.object(compare_cpu, "request", return_value={"status": "ok"}),
                patch.object(compare_cpu, "generate", return_value=("minta", 0.1)),
            ):
                compare_cpu.run_model("qwen", Path("server"), Path("model"), Path(output), 60)
            self.assertEqual(len((Path(output) / "qwen.jsonl").read_text().splitlines()), 30)
        process.terminate.assert_called_once()
        process.wait.assert_called_once()

    def test_completed_checkpoint_resume_never_starts_server(self):
        process = Mock()
        process.poll.return_value = None
        with tempfile.TemporaryDirectory() as output:
            path = Path(output)
            with (
                patch.object(compare_cpu, "start_server", return_value=process),
                patch.object(compare_cpu, "request", return_value={"status": "ok"}),
                patch.object(compare_cpu, "generate", return_value=("minta", 0.1)),
            ):
                expected = compare_cpu.run_model("qwen", Path("server"), Path("model"), path, 60)
            with patch.object(compare_cpu, "start_server") as start:
                actual = compare_cpu.run_model(
                    "qwen", Path("server"), Path("model"), path, 60, True
                )
            self.assertEqual(actual, expected)
            start.assert_not_called()
            with (path / "qwen.jsonl").open("a", encoding="utf-8") as stream:
                stream.write("{}\n")
            with self.assertRaises((ValueError, KeyError)):
                compare_cpu.read_checkpoint("qwen", path)


if __name__ == "__main__":
    unittest.main()
