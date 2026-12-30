import json

import pytest

from deploy import console


def test_kaggle_console_uses_selection_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(console, "plan", lambda *_: {"dataset": {"validation_count": 1}})
    commands = []

    def launch(command, **kwargs):
        commands.append(command)
        return object()

    monkeypatch.setattr(console.subprocess, "Popen", launch)
    config = {"snapshot": str(tmp_path), "root": str(tmp_path / "operations"),
              "protocol": str(tmp_path / "protocol"), "policy": str(tmp_path / "policy")}
    console.Jobs().start(config, "qwen17", tmp_path, backend="kaggle")
    assert commands[0][-2:] == ["--policy", config["policy"]]
    (tmp_path / "operations/champion.json").write_text('{}')
    console.Jobs().start(config, "qwen17", tmp_path, backend="kaggle")
    assert "--champion-envelope" not in commands[1]
    config["champion_envelope"] = str(tmp_path / "missing.json")
    with pytest.raises(ValueError, match="configured champion validation envelope"):
        console.Jobs().start(config, "qwen17", tmp_path, backend="kaggle")


def test_training_settings_preserve_required_model(tmp_path):
    config = {"root": str(tmp_path), "models": "qwen17"}
    assert console.training_settings(config) == {"backend": "local", "models": "qwen17"}
    assert console.save_training_settings(config, {"backend": "kaggle", "models": "qwen4"}) == {
        "backend": "kaggle",
        "models": "qwen17,qwen4",
    }
    assert console.training_settings(config)["backend"] == "kaggle"
    with pytest.raises(ValueError):
        console.save_training_settings(config, {"backend": "unknown", "models": "qwen17"})


@pytest.mark.parametrize(
    ("title", "preset", "backend"),
    [
        ("csango-training-models-qwen4", "models:qwen4", "local"),
        ("csango-training-kaggle-qwen4", "kaggle:models:qwen4", "kaggle"),
    ],
)
def test_console_consumes_trusted_dispatch_once(tmp_path, monkeypatch, title, preset, backend):
    head = "a" * 40
    run = {
        "id": 42,
        "event": "workflow_dispatch",
        "conclusion": "success",
        "head_branch": "master",
        "head_sha": head,
        "actor": {"login": "owner"},
        "path": ".github/workflows/continuous-training-request.yml",
        "display_title": title,
    }
    assert console.pending_dispatch([run], {42}, head, "owner") is None
    assert console.pending_dispatch([run], set(), head, "other") is None
    assert console.pending_dispatch([run], set(), "b" * 40, "owner") is None
    assert console.pending_dispatch([run], set(), head, "owner") == (42, preset)
    root = tmp_path / "operations"
    root.mkdir()
    (root / "champion.json").write_text(json.dumps({"release": head}), encoding="utf-8")
    (root / "console-automation.json").write_text(
        json.dumps({"baseline": str(tmp_path), "workflow_seen": []}), encoding="utf-8"
    )
    (tmp_path / "manifest.json").write_bytes(b"{}")
    (tmp_path / "train.jsonl").write_bytes(b"")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(console, "approved_head", lambda _: head)
    monkeypatch.setattr(console, "fetch_runs", lambda: [run])
    monkeypatch.setattr(console, "decide", lambda *_: {"retrain": False})
    monkeypatch.setattr(console, "plan", lambda *_: {"dataset": {"validation_count": 1}})

    class FakeJobs:
        def __init__(self):
            self.started = []

        def status(self):
            return {"id": None, "running": bool(self.started), "exit_code": None}

        def start(self, config, models, project, snapshot, backend="local"):
            self.started.append((models, backend))
            return {"id": "job"}

    jobs = FakeJobs()
    config = {
        "root": str(root),
        "snapshot": str(tmp_path),
        "protocol": "p",
        "policy": "p",
        "github_actor": "owner",
    }
    automation = console.Automation(config, jobs, tmp_path)  # type: ignore[arg-type]
    automation.tick()
    automation.tick()
    assert jobs.started == [("qwen17,qwen4", backend)]
    assert json.loads((root / "console-automation.json").read_bytes())["workflow_seen"] == [42]
