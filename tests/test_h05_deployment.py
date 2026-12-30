import json
import tempfile
import unittest
from pathlib import Path

from csango_llm.deployment.local import Champion, Provider, package, sha


def run_fixture(root: Path, name: str) -> Path:
    run = root / name
    adapter = run / "adapter"
    adapter.mkdir(parents=True)
    for file in ("adapter_config.json", "adapter_model.safetensors"):
        (adapter / file).write_text(name, encoding="utf-8")
    report = {
        "identity": {"config": {"model_id": "fixture", "revision": "a" * 40}},
        "versions": {"runtime": "fixture"},
        "export_sha256": {p.name: sha(p) for p in adapter.iterdir()},
    }
    (run / "training_report.json").write_text(json.dumps(report), encoding="utf-8")
    return run


class DeploymentTest(unittest.TestCase):
    def test_activation_and_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            first = run_fixture(root, "first")
            second = run_fixture(root, "second")
            initial = package(root, first, None, bootstrap=True)

            def factory(_, release):
                return Provider(lambda text, config: "translation", release)

            champion = Champion(root, factory)
            self.assertEqual(champion.activate(initial)["status"], "active")
            decision = root / "decision.json"
            decision.write_text(
                json.dumps(
                    {
                        "decision": "promote_local",
                        "selected": sha(second / "training_report.json"),
                        "champion": sha(first / "training_report.json"),
                    }
                ),
                encoding="utf-8",
            )
            next_release = package(root, second, decision)
            champion.factory = lambda _, release: Provider(lambda text, config: "", release)
            self.assertEqual(champion.activate(next_release)["status"], "failed")
            self.assertEqual(json.loads((root / "champion.json").read_bytes())["release"], initial)
            champion.factory = factory
            self.assertEqual(champion.activate(next_release)["status"], "active")
            self.assertEqual(champion.rollback()["release"], initial)
            self.assertEqual(Champion(root, factory).release, initial)

    def test_reject_modified_adapter_and_wrong_decision(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            run = run_fixture(root, "first")
            (run / "adapter" / "adapter_model.safetensors").write_text("changed")
            with self.assertRaises(ValueError):
                package(root, run, None, bootstrap=True)
            with self.assertRaises(ValueError):
                package(root, run, None)
