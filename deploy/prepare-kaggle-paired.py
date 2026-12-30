"""Stage only authorized train/validation pairs for a private Kaggle dataset.

This command never uploads data. The test file is deliberately never opened.
"""

import argparse
import hashlib
import json
from pathlib import Path


def stage(snapshot: Path, destination: Path) -> dict:
    manifest = json.loads((snapshot / "manifest.json").read_bytes())
    destination.mkdir(parents=True, exist_ok=False)
    counts = {}
    for split in ("train", "validation"):
        raw = (snapshot / (split + ".jsonl")).read_bytes()
        expected = manifest.get("sha256", {}).get(split)
        if expected and hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("snapshot checksum mismatch")
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if any(
            r.get("split") != split
            or not isinstance(r.get("hu"), str)
            or not r["hu"].strip()
            or not isinstance(r.get("cs_text"), str)
            or not r["cs_text"].strip()
            for r in rows
        ):
            raise ValueError("invalid paired split")
        # Exclude identifiers, groups, locations and all other source metadata.
        output = "".join(
            json.dumps({"hu": r["hu"], "cs_text": r["cs_text"]}, ensure_ascii=False) + "\n"
            for r in rows
        )
        (destination / (split + ".jsonl")).write_text(output, encoding="utf-8")
        counts[split] = len(rows)
    if not counts["train"]:
        raise ValueError("empty training split")
    metadata = {
        "title": "CsangoLLM private paired research v1",
        "id": "leventecsibi/csangollm-private-paired-v1",
        "licenses": [{"name": "other"}],
    }
    (destination / "dataset-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(stage(args.snapshot, args.destination))
