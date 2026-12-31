"""Bounded synthetic-only connectivity probe for the local TextGenHub CLI."""

import argparse
import json
import subprocess
import time
from pathlib import Path

VERSION = "3.5.1"
PROMPT = "Synthetic connectivity check. Reply exactly: CSANGO_E04_OK"
EXPECTED = "CSANGO_E04_OK"


def probe(executable: Path, session: int, model: str | None = None, *, run=subprocess.run) -> dict:
    """Use an existing session. Never accept corpus text or expose CLI logs."""
    if type(session) is not int or session < 0:
        raise ValueError("an existing nonnegative session index is required")
    python = executable.with_name("python.exe" if executable.suffix == ".exe" else "python")
    version = run(
        [str(python), "-c", "import importlib.metadata as m; print(m.version('textgenhub'))"],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
    )
    if version.returncode or version.stdout.strip() != VERSION:
        raise ValueError("TextGenHub 3.5.1 is required")
    args = [str(executable), "chatgpt", "--session", str(session), "--max-trials", "1",
            "--selection-failure", "error", "--output-format", "raw", "--prompt", PROMPT]
    if model:
        args.extend(["--model", model])
    started = time.monotonic()
    try:
        result = run(args, capture_output=True, text=True, encoding="utf-8", timeout=300,
                     check=False)
        ok = result.returncode == 0 and result.stdout.strip() == EXPECTED
        status = "ok" if ok else "unexpected_response_or_cli_error"
    except subprocess.TimeoutExpired:
        ok, status = False, "timeout"
    return {"kind": "live_synthetic_connectivity", "textgenhub_version": VERSION,
            "status": status, "passed": ok, "requested_model": model,
            "model_identity_verified": False, "corpus_sent": False,
            "elapsed_ms": round((time.monotonic() - started) * 1000)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--session", type=int, required=True)
    parser.add_argument("--model")
    args = parser.parse_args()
    result = probe(args.executable, args.session, args.model)
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
