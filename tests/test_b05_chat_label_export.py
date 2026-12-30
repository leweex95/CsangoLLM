"""Dry-run tests use fixed synthetic text and no external transport."""

import json
import subprocess

import pytest

from csango_llm.data.processing import chat_label_export


def test_dry_run_never_starts_a_process(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("unexpected subprocess")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    result = chat_label_export.dry_run()
    assert result["live_available"] is False
    assert result["mode"] == "synthetic_dry_run"
    prompt = result["prompt"]
    assert isinstance(prompt, str)
    assert chat_label_export.SYNTHETIC_TEXT in prompt


def test_export_is_exclusive_and_confined(tmp_path):
    root = tmp_path / "artifacts"
    root.mkdir()
    output = root / "example.json"
    chat_label_export.export_dry_run(output, root)
    assert json.loads(output.read_text(encoding="utf-8"))["live_available"] is False
    with pytest.raises(FileExistsError):
        chat_label_export.export_dry_run(output, root)
    with pytest.raises(ValueError, match="within artifacts"):
        chat_label_export.export_dry_run(tmp_path / "outside.json", root)


def test_cli_requires_explicit_dry_run(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["chat_label_export"])
    with pytest.raises(SystemExit) as exc:
        chat_label_export.main()
    assert exc.value.code != 0
    monkeypatch.setattr("sys.argv", ["chat_label_export", "--dry-run"])
    chat_label_export.main()
    assert json.loads(capsys.readouterr().out)["mode"] == "synthetic_dry_run"
