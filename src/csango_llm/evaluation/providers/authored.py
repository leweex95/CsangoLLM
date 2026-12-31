"""Local scoring for independently composed, unverified synthetic proposals.

This diagnostic accepts manually supplied predictions only. It has no provider
transport and does not open corpus or sealed-test files.
"""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from csango_llm.evaluation.runner import ModelConfig, evaluate


def score_proposals(pairs: list[tuple[str, str]], predictions: list[str] | None = None) -> dict:
    """Score manual predictions or a source-copy sanity baseline."""
    if not pairs or any(not isinstance(s, str) or not s.strip() for pair in pairs for s in pair):
        raise ValueError("nonempty authored text pairs required")
    if len({source for source, _ in pairs}) != len(pairs):
        raise ValueError("duplicate source")
    if predictions is None:
        predictions = [source for source, _ in pairs]
        kind = "source_copy_sanity"
    else:
        kind = "manually_supplied_predictions"
    if len(predictions) != len(pairs) or not all(isinstance(p, str) for p in predictions):
        raise ValueError("one text prediction per authored pair is required")
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        rows = [{"id": f"authored-{i}", "split": "validation", "group_id": f"proposal-{i}",
                 "hu": hu, "cs_text": cs} for i, (hu, cs) in enumerate(pairs)]
        data = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode()
        (directory / "validation.jsonl").write_bytes(data)
        manifest = {"dataset_version": "e04-authored-proposals-v1", "validation": {
            "file": "validation.jsonl", "count": len(rows),
            "sha256": hashlib.sha256(data).hexdigest()}}
        by_source = dict(zip((hu for hu, _ in pairs), predictions, strict=True))
        config = ModelConfig(kind, "local-v1", None, "{source}", {}, 42)
        result = evaluate(directory, manifest, config, lambda source, _: by_source[source])
    return {"run_kind": kind, "reference_status": "authored proposals, linguistically unverified",
            "result": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=Path, required=True, help="local proposal manifest")
    parser.add_argument("--predictions", type=Path, help="optional manually supplied JSON list")
    parser.add_argument("--output", type=Path, required=True, help="new private receipt path")
    args = parser.parse_args()
    predictions = (
        json.loads(args.predictions.read_text(encoding="utf-8")) if args.predictions else None
    )
    manifest = json.loads(args.pairs.read_text(encoding="utf-8"))
    if (manifest.get("kind") != "independently_authored_proposals"
            or manifest.get("split") != "validation"):
        raise ValueError("only explicitly authored validation proposals are accepted")
    pairs = [(row["source"], row["proposal"]) for row in manifest["pairs"]]
    receipt = score_proposals(pairs, predictions)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, ensure_ascii=False, indent=2)
    print(json.dumps({"run_kind": receipt["run_kind"],
                      "failures": receipt["result"]["failures"],
                      "metrics": receipt["result"]["summary"]["metrics"]}))


if __name__ == "__main__":
    main()

