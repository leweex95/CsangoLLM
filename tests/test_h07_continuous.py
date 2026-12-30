"""Synthetic end-to-end acceptance of the private improvement loop."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_h01_paired_snapshot import fixture
from test_h05_deployment import run_fixture

from csango_llm.data.processing.v1_research import sha
from csango_llm.data.releases.paired_snapshot import build, encode
from csango_llm.deployment.local import Champion, Provider, package
from csango_llm.deployment.local import sha as file_sha
from csango_llm.deployment.release_summary import summary
from csango_llm.drift.decision import decide
from csango_llm.orchestration.pipeline import run_pipeline
from csango_llm.orchestration.runner import plan
from csango_llm.selection.promotion import collect, compare


class ContinuousTest(unittest.TestCase):
    def test_synthetic_loop(self):
        inputs = fixture()
        val = json.loads(inputs["validation_candidates"].splitlines()[0])
        extra = val | {
            "id": "c",
            "record_id": "r-c",
            "group_id": "g-c",
            "document_group": "d-c",
            "speaker_group": "s-c",
            "cs_text": "target c",
        }
        inputs["validation_candidates"] = encode([val, extra])
        studio = json.loads(inputs["validation_studio"])
        studio["lexicon"].append({"id": "c", "source": "target c"})
        studio["entries"]["c"] = {"status": "reviewed", "tags": [], "translation": "input c"}
        inputs["validation_studio"] = json.dumps(studio).encode()
        assignments = [json.loads(line) for line in inputs["assignments"].splitlines()]
        assignments.append({k: v for k, v in extra.items() if k != "cs_text"} | {"id": "r-c"})
        inputs["assignments"] = encode(assignments)
        manifest = json.loads(inputs["manifest"])
        manifest["sha256"]["validation/candidates.jsonl"] = sha(inputs["validation_candidates"])
        inputs["manifest"] = json.dumps(manifest).encode()
        inputs["quarantine"] = json.dumps(
            {"assignment_sha256": sha(inputs["assignments"]), "excluded_ids": ["excluded"]}
        ).encode()
        pin = sha(inputs["quarantine"])
        old_files, old_manifest = build(inputs, "v1.0.0", pin)
        previous = old_files | {"manifest": json.dumps(old_manifest).encode()}
        train = json.loads(inputs["train_studio"])
        train["entries"]["a"]["translation"] = "corrected input"
        inputs["train_studio"] = json.dumps(train).encode()
        files, current = build(inputs, "v1.1.0", pin, previous)
        new_manifest = json.dumps(current).encode()
        drift = decide(
            (previous["manifest"], old_files["train"]),
            (new_manifest, files["train"]),
            min_changes=1,
        )
        self.assertTrue(drift["retrain"])
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            snapshot = root / "v1.1.0"
            snapshot.mkdir()
            for name, data in files.items():
                (snapshot / (name + ".jsonl")).write_bytes(data)
            (snapshot / "manifest.json").write_bytes(new_manifest)
            (snapshot / "test.jsonl").write_text("SEALED", encoding="utf-8")
            self.assertEqual(len(plan(snapshot, "comparison")["candidates"]), 2)
            first, second = run_fixture(root, "first"), run_fixture(root, "second")
            base_id, next_id = (file_sha(p / "training_report.json") for p in (first, second))
            protocol = {"prompt": "{source}", "decoding": {"do_sample": False}}
            base = collect(snapshot, base_id, protocol, lambda p, c: "wrong")
            better = collect(snapshot, next_id, protocol, lambda p, c: "target " + p[-1])
            policy = {"minimum_gain": 1, "bootstrap": 100, "seed": 42}
            decision = compare(snapshot, base, [better], policy)
            self.assertEqual(decision["selected"], next_id)
            self.assertEqual(
                compare(snapshot, base, [base | {"model_identity": next_id}], policy)["decision"],
                "retain_champion",
            )
            champion = Champion(root, lambda _, release: Provider(lambda t, c: "smoke", release))
            initial = package(root, first, None, bootstrap=True)
            champion.activate(initial)
            receipt = root / "decision.json"
            receipt.write_text(json.dumps(decision), encoding="utf-8")
            release = package(root, second, receipt)
            champion.factory = lambda _, release: Provider(lambda t, c: "", release)
            self.assertEqual(champion.activate(release)["status"], "failed")
            champion.factory = lambda _, release: Provider(lambda t, c: "smoke", release)
            result = champion.activate(release)
            self.assertEqual(result["status"], "active")
            self.assertEqual(champion.rollback()["release"], initial)
            report = summary(decision, drift, result)
            self.assertEqual(report["dataset_version"], "v1.1.0")
            self.assertNotIn("SEALED", json.dumps(report))

            def fake_train(snapshot, output, planned, devices):
                output.mkdir()
                for item in planned["candidates"]:
                    run_fixture(output, item["name"])

            class Model:
                def __init__(self, path, device):
                    self.identity = file_sha(path / "training_report.json")
                    self.good = path.name != "first"

                def __call__(self, prompt, decoding):
                    return "target " + prompt[-1] if self.good else "wrong"

            torch = SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda: None))
            with (
                patch.dict(sys.modules, {"torch": torch}),
                patch("csango_llm.orchestration.pipeline.execute", fake_train),
                patch("csango_llm.orchestration.pipeline.GpuInference", Model),
            ):
                outcome = run_pipeline(
                    snapshot, root / "pipeline", root, protocol, policy, "comparison", [0], drift
                )
            self.assertEqual(outcome["decision"], "promote_local")
            self.assertTrue((root / "requests" / outcome["request"]).exists())
