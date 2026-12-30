"""Build a static console from public project and annotation studio sources."""

import argparse
import shutil
import subprocess
from pathlib import Path


def build(project: Path, studio: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for name in (
        "index.html",
        "studio.html",
        "console.css",
        "console.js",
        "style.css",
        "app.js",
        "release-gate.js",
    ):
        shutil.copy2(studio / name, output / name)
    (output / "data").mkdir(exist_ok=True)
    for name in ("lexicon.json", "annotations.json"):
        shutil.copy2(studio / "data" / name, output / "data" / name)
    subprocess.run(
        ["node", str(project / "web/monitoring/build.mjs"), str(output / "lab/monitor")], check=True
    )
    subprocess.run(
        ["node", str(project / "web/translator/build.mjs"), str(output / "lab/translator")],
        check=True,
    )
    target = output / "lab/console"
    target.mkdir(parents=True, exist_ok=True)
    for name in ("operations.html", "operations.js", "public-status.json"):
        shutil.copy2(project / "web/console" / name, target / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(Path(__file__).resolve().parents[1], args.studio.resolve(), args.output.resolve())
