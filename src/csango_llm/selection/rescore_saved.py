"""Re-score checksum-bound saved validation envelopes without opening test data."""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from csango_llm.evaluation.metrics import chrf_pp
from csango_llm.training.research_data import load


def file_sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rescore(snapshot: Path, uploaded: Path, runs: dict[str, Path]) -> dict:
    """Verify upload ordering and artifact bindings before scoring matched records."""
    start = time.perf_counter()
    _, rows, meta = load(snapshot / "manifest.json")
    if not rows or not runs:
        raise ValueError("validation and saved runs required")
    upload_rows = [
        json.loads(line) for line in (uploaded / "validation.jsonl").read_bytes().splitlines()
    ]
    if len(upload_rows) != len(rows) or any(
        any(a.get(k) != b[k] for k in ("hu", "cs_text"))
        for a, b in zip(upload_rows, rows, strict=True)
    ):
        raise ValueError("uploaded validation differs from frozen validation")
    hashes = {s: file_sha(uploaded / (s + ".jsonl")) for s in ("train", "validation")}
    refs = [row["cs_text"] for row in rows]

    def scores(records: list[dict]) -> list[float]:
        if len(records) != len(refs):
            raise ValueError("prediction count differs")
        return [
            chrf_pp(["" if p["failed"] else p["output"]], [ref])
            for p, ref in zip(records, refs, strict=True)
        ]

    results = {}
    for name, run in sorted(runs.items()):
        saved = json.loads((run / "selection.json").read_bytes())
        if any(saved[s + "_sha256"] != h for s, h in hashes.items()):
            raise ValueError("upload checksum differs")
        if file_sha(run / "report.json") != saved["report_sha256"]:
            raise ValueError("report checksum differs")
        inventory = saved["adapter_files"]
        if not {"adapter_config.json", "adapter_model.safetensors"} <= inventory.keys():
            raise ValueError("adapter inventory required")
        root = (run / "adapter").resolve()
        for filename, expected in inventory.items():
            path = (root / filename).resolve()
            if not path.is_relative_to(root) or file_sha(path) != expected:
                raise ValueError("adapter checksum differs")
        candidate = scores(saved["records"])
        baseline = saved.get("baseline_records")
        base_scores = scores(baseline) if baseline is not None else None
        results[name] = {
            "model": saved["model"],
            "revision": saved["revision"],
            "mean_sentence_chrf": statistics.mean(candidate),
            "failures": sum(p["failed"] for p in saved["records"]),
            "adapter_files_verified": len(inventory),
            "matched_base_mean": statistics.mean(base_scores) if base_scores else None,
            "matched_delta": statistics.mean(
                a - b for a, b in zip(candidate, base_scores, strict=True)
            ) if base_scores else None,
        }
    return {
        "kind": "local_saved_validation_rescore",
        "count": len(rows),
        "groups": len({r["group_id"] for r in rows}),
        "snapshot_sha256": meta["manifest_sha256"],
        "models": results,
        "elapsed_seconds": time.perf_counter() - start,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "uploaded", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--run", action="append", required=True, help="NAME=directory")
    args = parser.parse_args()
    runs = {}
    for value in args.run:
        name, sep, path = value.partition("=")
        if not name or not sep or name in runs or not path:
            parser.error("runs must be unique NAME=directory entries")
        runs[name] = Path(path)
    report = rescore(args.snapshot, args.uploaded, runs)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
