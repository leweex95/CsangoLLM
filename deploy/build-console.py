"""Build a static console from public project and annotation studio sources."""

import argparse
import hashlib
import re
import runpy
import shutil
from pathlib import Path


def fingerprint(output: Path) -> None:
    """Version entry points and their assets so browsers pick up new deployments."""
    digest = hashlib.sha256()
    for path in sorted(p for p in output.rglob("*") if p.is_file()):
        digest.update(path.relative_to(output).as_posix().encode())
        digest.update(path.read_bytes())
    revision = digest.hexdigest()[:12]
    routes = output / "console.js"
    text = routes.read_text(encoding="utf-8")
    text = re.sub(
        r"(:\s*')([^']+\.html(?:\?[^']*)?)(')",
        lambda m: m[1] + m[2] + ("&" if "?" in m[2] else "?") + "v=" + revision + m[3],
        text,
    )
    routes.write_text(text, encoding="utf-8")
    for page in output.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        text = re.sub(
            r'((?:src|href)="(?!https?://|//)[^"?#]+\.(?:js|mjs|css))(")',
            lambda m: m[1] + "?v=" + revision + m[2],
            text,
        )
        page.write_text(text, encoding="utf-8")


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
    # Source builds are validated in CI. Copy their static files without
    # starting Node in the Windows scheduled task.
    for source, target, names in (
        ("monitoring", "monitor", (
            "index.html", "style.css", "app.js", "monitor.js", "runs.json", "fixture.json",
            "partitions.html", "partitions.css", "partitions.js", "partitions-app.js",
            "partitions.json", "partitions-fixture.json", "runtime.js", "runtime-app.js",
            "usage.js", "usage.json", "continuous.html", "continuous.js", "continuous-app.js",
            "continuous.json", "continuous-fixture.json",
        )),
        ("translator", "translator", ("index.html", "style.css", "app.js", "client.js")),
    ):
        destination = output / "lab" / target
        destination.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copy2(project / "web" / source / name, destination / name)
    target = output / "lab/console"
    target.mkdir(parents=True, exist_ok=True)
    for name in (
        "operations.html", "operations.js", "operations-theme.css", "bridge.js",
        "public-status.json", "data-profile.json"
    ):
        shutil.copy2(project / "web/console" / name, target / name)
    lexical = runpy.run_path(str(project / "web/language-data/build.py"))["build"]
    lexical(output / "lab/lexicon")
    fingerprint(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(Path(__file__).resolve().parents[1], args.studio.resolve(), args.output.resolve())
