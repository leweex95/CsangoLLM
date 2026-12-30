"""Start the local console directly from a Windows scheduled task."""

import argparse
import contextlib
import os
import runpy
import sys
import traceback
from pathlib import Path

PROJECT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(PROJECT / "src"))


def build_site(studio: Path, site: Path) -> None:
    build = runpy.run_path(str(PROJECT / "deploy/build-console.py"))["build"]
    build(PROJECT, studio, site)


def prepare_site(studio: Path, site: Path) -> None:
    from csango_llm.git_revision import revision

    marker = site / ".source-revisions"
    current = f"{revision(PROJECT)} {revision(studio)}"
    previous = marker.read_text(encoding="ascii").strip() if marker.is_file() else ""
    if previous != current or not (site / "index.html").is_file():
        build_site(studio, site)
        marker.write_text(current, encoding="ascii")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18770)
    args = parser.parse_args()
    root = Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM"
    root.mkdir(parents=True, exist_ok=True)
    with (root / "console-python.log").open("a", encoding="utf-8", buffering=1) as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            try:
                print("Starting console launcher", flush=True)
                site = root / "console-site"
                os.environ["PYTHONPATH"] = str(PROJECT / "src")
                prepare_site(args.studio, site)
                print("Console site ready", flush=True)
                sys.argv = [str(PROJECT / "deploy/console.py"), "--site", str(site),
                            "--config", str(args.config), "--port", str(args.port)]
                runpy.run_path(sys.argv[0], run_name="__main__")
            except Exception:
                traceback.print_exc(file=log)
                raise


if __name__ == "__main__":
    main()
