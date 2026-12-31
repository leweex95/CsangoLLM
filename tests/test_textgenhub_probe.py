import subprocess
from pathlib import Path

import pytest

from csango_llm.evaluation.providers.textgenhub_probe import EXPECTED, PROMPT, probe


def test_probe_pins_version_and_sends_only_synthetic_prompt():
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        output = "3.5.1" if len(calls) == 1 else EXPECTED
        return subprocess.CompletedProcess(args, 0, output, "secret")

    result = probe(Path("textgenhub.exe"), 6, run=run)
    assert result["passed"] and not result["corpus_sent"]
    assert not result["model_identity_verified"]
    assert calls[1][-1] == PROMPT
    assert calls[1][calls[1].index("--session") + 1] == "6"
    assert "secret" not in str(result)


def test_probe_rejects_wrong_version_and_invalid_session():
    def old(args, **kwargs):
        return subprocess.CompletedProcess(args, 0, "3.4.3", "")

    with pytest.raises(ValueError):
        probe(Path("textgenhub.exe"), 1, run=old)
    with pytest.raises(ValueError):
        probe(Path("textgenhub.exe"), -1, run=old)


def test_probe_timeout_is_reported_without_logs():
    def run(args, **kwargs):
        if "-c" in args:
            return subprocess.CompletedProcess(args, 0, "3.5.1", "")
        raise subprocess.TimeoutExpired(args, 300)

    assert probe(Path("textgenhub.exe"), 1, run=run)["status"] == "timeout"
