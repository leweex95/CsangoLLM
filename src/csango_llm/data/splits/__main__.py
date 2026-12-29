"""Local JSONL partition command. Output directories must be new."""

import argparse
import json
from pathlib import Path

from .partition import Release, SplitConfig, partition, partition_source, write_release


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--source", action="store_true", help="partition A02 raw transcripts")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ratios", type=float, nargs=3, default=(0.8, 0.1, 0.1))
    parser.add_argument(
        "--sessions", type=Path, help="JSON object mapping record IDs to session IDs"
    )
    parser.add_argument("--frozen", type=Path, help="previous release directory")
    args = parser.parse_args()
    try:
        rows = [
            json.loads(line)
            for line in args.input.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        sessions = json.loads(args.sessions.read_text(encoding="utf-8")) if args.sessions else None
        frozen = None
        if args.frozen:
            frozen = Release(
                [
                    json.loads(line)
                    for line in (args.frozen / "split_assignment.jsonl")
                    .read_text(encoding="utf-8")
                    .splitlines()
                ],
                json.loads((args.frozen / "split_manifest.json").read_text(encoding="utf-8")),
                json.loads(
                    (args.frozen / "group_duplicate_audit.json").read_text(encoding="utf-8")
                ),
            )
        cfg = SplitConfig(seed=args.seed, ratios=tuple(args.ratios))
        run = partition_source if args.source else partition
        write_release(
            run(rows, args.version, cfg, session_groups=sessions, frozen=frozen), args.output
        )
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"partition failed: {exc}\n")


if __name__ == "__main__":
    main()
