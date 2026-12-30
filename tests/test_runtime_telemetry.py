"""Telemetry tests using a synthetic provider and temporary receipts."""

import json
import tempfile
import time
import unittest
from pathlib import Path

from csango_llm.inference.telemetry import ObservedService, RuntimeTelemetry


class FixtureProvider:
    is_mock = False
    model_id = "fixture"
    model_version = "fixture-v1"

    def available(self) -> bool:
        return True

    def translate(self, text: str, model: str | None = None) -> str:
        return "fixture output"


class TelemetryTest(unittest.TestCase):
    def test_receipt_counts_and_excludes_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "runtime.json"
            telemetry = RuntimeTelemetry(path, interval=0.02)
            service = ObservedService(FixtureProvider(), telemetry=telemetry)
            try:
                telemetry.start(service.ready)
                self.assertEqual(service.translate({"text": "private input"})[0], 200)
                self.assertEqual(service.translate({"text": ""})[0], 400)
                deadline = time.monotonic() + 2
                while json.loads(path.read_text("utf-8"))["request_count"] != 2:
                    if time.monotonic() > deadline:
                        self.fail("periodic receipt was not updated")
                    time.sleep(0.01)
                raw = path.read_text("utf-8")
                receipt = json.loads(raw)
                self.assertEqual(set(receipt), {"schema_version", "generated_at", "request_count",
                                                "failure_count", "mean_latency_ms", "status"})
                self.assertEqual(receipt["failure_count"], 1)
                self.assertEqual(receipt["status"], "ok")
                self.assertGreaterEqual(receipt["mean_latency_ms"], 0)
                self.assertNotIn("private input", raw)
                self.assertNotIn("fixture", raw)
            finally:
                service.close()
                telemetry.stop()
            self.assertEqual(json.loads(path.read_text("utf-8"))["status"], "stopped")

    def test_empty_and_degraded_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            telemetry = RuntimeTelemetry(Path(directory) / "runtime.json")
            receipt = telemetry.snapshot(False)
            self.assertEqual(receipt["status"], "degraded")
            self.assertIsNone(receipt["mean_latency_ms"])
            self.assertEqual(receipt["request_count"], 0)

    def test_invalid_interval(self):
        with tempfile.TemporaryDirectory() as directory:
            for interval in (0, -1, float("nan"), float("inf")):
                with self.assertRaises(ValueError):
                    RuntimeTelemetry(Path(directory) / "runtime.json", interval)


if __name__ == "__main__":
    unittest.main()
