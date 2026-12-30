"""Verify the dashboard's aggregate fixture against the shared A02 contract."""

import json
import subprocess
from pathlib import Path

from contracts.validate import check

HERE = Path(__file__).resolve().parent


def test_aggregate_contract() -> None:
    fixture = json.loads((HERE / "fixture.json").read_text(encoding="utf-8"))
    for run in fixture["runs"]:
        if run["summary"] is not None:
            assert check("evaluation_summary", run["summary"]) == []


def test_dashboard_node() -> None:
    subprocess.run(["node", "--test", "dashboard.test.js"], cwd=HERE, check=True)
