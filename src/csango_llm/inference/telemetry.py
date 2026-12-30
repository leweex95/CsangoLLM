"""Aggregate-only local API telemetry with atomic periodic receipts."""

import json
import math
import os
import tempfile
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csango_llm.api.service import Response, Service


class RuntimeTelemetry:
    """Cumulative measurements since process start. Never stores request bodies."""

    def __init__(self, path: Path, interval: float = 10):
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("telemetry interval must be positive and finite")
        self.path = path.resolve()
        root = Path(__file__).resolve().parents[3]
        if self.path.is_relative_to(root) and not self.path.is_relative_to(root / "artifacts"):
            raise ValueError("place telemetry outside the repository or under ignored artifacts")
        if not self.path.parent.is_dir():
            raise ValueError("telemetry directory must already exist")
        self.interval = interval
        self.lock = threading.Lock()
        self.requests = 0
        self.failures = 0
        self.latency_sum_ms = 0.0
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    def record(self, status: int, elapsed_ms: float) -> None:
        with self.lock:
            self.requests += 1
            self.failures += int(status >= 400)
            self.latency_sum_ms += elapsed_ms

    def snapshot(self, healthy: bool, *, stopped: bool = False) -> dict[str, Any]:
        with self.lock:
            return {
                "schema_version": 1,
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "request_count": self.requests,
                "failure_count": self.failures,
                "mean_latency_ms": round(self.latency_sum_ms / self.requests, 3)
                if self.requests else None,
                "status": "stopped" if stopped else ("ok" if healthy else "degraded"),
            }

    def write(self, healthy: bool, *, stopped: bool = False) -> None:
        payload = self.snapshot(healthy, stopped=stopped)
        fd, name = tempfile.mkstemp(prefix=".telemetry-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def start(self, health: Callable[[], bool]) -> None:
        if self.thread is not None:
            raise RuntimeError("telemetry already started")
        self.write(health())

        def loop() -> None:
            while not self.stop_event.wait(self.interval):
                try:
                    self.write(health())
                except OSError:
                    # Do not log paths or request data. The next interval retries.
                    continue

        self.thread = threading.Thread(target=loop, name="runtime-telemetry", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join()
            self.write(False, stopped=True)


class ObservedService(Service):
    """Measure translation responses without retaining request or response content."""

    def __init__(self, *args: Any, telemetry: RuntimeTelemetry, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.telemetry = telemetry

    def translate(self, body: Any) -> Response:
        started = time.perf_counter()
        status = 500
        try:
            response = super().translate(body)
            status = response[0]
            return response
        finally:
            self.telemetry.record(status, (time.perf_counter() - started) * 1000)
