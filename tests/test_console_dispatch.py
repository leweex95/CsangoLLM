import json

from deploy import console


def test_console_consumes_trusted_dispatch_once(tmp_path, monkeypatch):
    head = "a" * 40
    run = {
        "id": 42,
        "event": "workflow_dispatch",
        "conclusion": "success",
        "head_branch": "master",
        "head_sha": head,
        "actor": {"login": "owner"},
        "path": ".github/workflows/continuous-training-request.yml",
        "display_title": "csango-training-models-qwen4",
    }
    assert console.pending_dispatch([run], {42}, head, "owner") is None
    assert console.pending_dispatch([run], set(), head, "other") is None
    assert console.pending_dispatch([run], set(), "b" * 40, "owner") is None
    assert console.pending_dispatch([run], set(), head, "owner") == (42, "models:qwen4")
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

        def start(self, config, models, project, snapshot):
            self.started.append(models)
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
    assert jobs.started == ["qwen17,qwen4"]
    assert json.loads((root / "console-automation.json").read_bytes())["workflow_seen"] == [42]
