"""Local synthetic-only dry run for the optional textgenhub B05 integration.

textgenhub 1.2.2 imports may run npm install. Its ChatGPT CLI can launch a
visible persistent browser, close other ChatGPT tabs, and log prompts and
responses. The Python wrapper forwards subprocess logs and has no hard process
timeout. A retry limit alone cannot isolate that browser or suppress its logs.
Consequently this module has no live mode and never imports or starts the library.
An isolated, approved transport with bounded execution and protected logs is
needed before a live integration can be enabled.

Run with `python -m csango_llm.data.processing.chat_label_export --dry-run`.
The optional output path must be a new file under the repository's artifacts/.
"""

import argparse
import json
from pathlib import Path

from .chat_label_prompt import build_prompt

SYNTHETIC_TEXT = "A minta mondat itt szerepel."


def dry_run() -> dict[str, str | bool]:
    """Render a fixed synthetic example without external processing."""
    return {
        "mode": "synthetic_dry_run",
        "live_available": False,
        "prompt": build_prompt(SYNTHETIC_TEXT),
        "blocker": "Browser session isolation and prompt logging cannot be controlled by the API.",
    }


def export_dry_run(path: Path, artifacts_root: Path) -> None:
    """Write a new synthetic-only report within the designated artifact directory."""
    target = path.resolve()
    if not target.is_relative_to(artifacts_root.resolve()):
        raise ValueError("output must be within artifacts")
    with target.open("x", encoding="utf-8") as stream:
        json.dump(dry_run(), stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", required=True)
    parser.add_argument("--output", type=Path, help="New file under ignored artifacts/")
    args = parser.parse_args()
    if args.output is None:
        print(json.dumps(dry_run(), ensure_ascii=False, indent=2))
    else:
        root = Path(__file__).resolve().parents[4] / "artifacts"
        export_dry_run(args.output, root)


if __name__ == "__main__":
    main()
