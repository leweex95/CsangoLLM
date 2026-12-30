import json
import tempfile
import unittest
from pathlib import Path

from csango_llm.data.processing.v1_research import sha
from csango_llm.orchestration.runner import WORKFLOW, configurations, github_request, plan
from csango_llm.orchestration.watch import snapshots


def snapshot(root):
    root.mkdir()
    files = {}
    for split in ("train", "validation"):
        row = {
            "id": split,
            "group_id": split,
            "split": split,
            "hu": split + " input",
            "cs_text": split + " target",
            "label_strength": "weak",
        }
        data = (json.dumps(row) + "\n").encode()
        (root / (split + ".jsonl")).write_bytes(data)
        files[split] = sha(data)
    (root / "manifest.json").write_text(
        json.dumps(
            {
                "kind": "private_weak_research",
                "version": root.name,
                "sha256": files,
                "counts": {"train": 1, "validation": 1},
                "test_payload_accessed": False,
            }
        ),
        encoding="utf-8",
    )


class OrchestrationTest(unittest.TestCase):
    def test_plan_and_drift(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "v1.0.0"
            snapshot(root)
            p = plan(root, "comparison")
            self.assertEqual(len(p["candidates"]), 2)
            decision = Path(d) / "decision.json"
            decision.write_text(
                json.dumps(
                    {
                        "new_train_sha256": p["dataset"]["split_sha256"]["train"],
                        "retrain": False,
                    }
                ),
                encoding="utf-8",
            )
            self.assertFalse(plan(root, "small", decision)["run"])
            self.assertEqual(snapshots(Path(d)), [root])

    def test_request_requires_trusted_identity(self):
        run = {
            "event": "workflow_dispatch",
            "conclusion": "success",
            "head_branch": "master",
            "head_sha": "a" * 40,
            "actor": {"login": "owner"},
            "path": WORKFLOW,
            "display_title": "csango-training-request-comparison",
        }
        self.assertEqual(github_request(run, "a" * 40, "owner"), "comparison")
        self.assertEqual(
            github_request(
                run | {"display_title": "csango-training-kaggle-qwen4"}, "a" * 40, "owner"
            ),
            "kaggle:models:qwen4",
        )
        for key, value in (
            ("head_sha", "b" * 40),
            ("event", "pull_request"),
            ("display_title", "untrusted"),
            ("actor", {"login": "other"}),
        ):
            with self.assertRaises(ValueError):
                github_request(run | {key: value}, "a" * 40, "owner")
        self.assertEqual(len(configurations("small")), 1)
