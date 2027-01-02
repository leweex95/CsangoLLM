"""Local ÚESz minimal-profile extraction and independent audit preparation."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import random
import time
from pathlib import Path

from csango_llm.data import uesz, uesz_wordbank, uesz_wordbank_audit


def pipeline_hash() -> str:
    h = hashlib.sha256()
    for module in (uesz, uesz_wordbank, uesz_wordbank_audit):
        filename = module.__file__
        if filename is None:
            raise RuntimeError("Module has no source file")
        h.update(Path(filename).read_bytes())
    h.update(Path(__file__).read_bytes())
    return h.hexdigest()


def authorized(rights: dict, source_hash: str) -> bool:
    return (rights.get("source_sha256") == source_hash
            and bool(rights.get("permission_reference"))
            and all(rights.get(k) is True for k in ("local_storage", "extraction", "research")))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--rights", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--gate", type=Path)
    parser.add_argument("--audit-pages", type=int, default=0)
    parser.add_argument("--holdout-after", type=Path, action="append", default=[],
                        help="Prior exposure manifests; exclude every referenced page")
    parser.add_argument("--seed", type=int, default=173903)
    args = parser.parse_args()
    if "artifacts" not in args.work.resolve().parts:
        parser.error("Work must be under ignored artifacts/")
    if uesz.VERSION != 8:
        parser.error("This profile requires the canonical ÚESz v8 parser")
    digest = uesz.sha256(args.pdf)
    rights = json.loads(args.rights.read_text(encoding="utf-8"))
    if not authorized(rights, digest):
        parser.error("Local research and extraction permission is unverified")
    ph = pipeline_hash()
    if not args.audit_pages:
        if not args.gate or not uesz_wordbank_audit.gate(
                json.loads(args.gate.read_text(encoding="utf-8")), digest, ph):
            parser.error("A passing independent minimal-profile audit is required")
    start = time.monotonic()
    args.work.mkdir(parents=True, exist_ok=True)
    entries, _ = uesz.index_pdf(args.pdf, args.work / "checkpoints")
    if args.audit_pages:
        pymupdf = importlib.import_module("pymupdf")

        with pymupdf.open(args.pdf) as document:
            pages = set(range(1, len(document) + 1))
        exclusions = []
        for path in args.holdout_after:
            prior = json.loads(path.read_text(encoding="utf-8"))
            if prior["source_sha256"] != digest:
                parser.error("Prior manifest must refer to the same source")
            exclusions.append(hashlib.sha256(path.read_bytes()).hexdigest())
            pages.difference_update(prior.get("pages", []))
            pages.difference_update(r["page"] for r in prior.get("fresh", []))
        pages = sorted(pages)
        if args.audit_pages < 10 or args.audit_pages > len(pages):
            parser.error("Select at least ten available pages")
        # Stratify across the volume, independently of parser output fields.
        rng = random.Random(args.seed)
        selected = sorted(rng.choice(pages[i * len(pages) // args.audit_pages:
                                            (i + 1) * len(pages) // args.audit_pages])
                          for i in range(args.audit_pages))
        manifest = {"pages": selected, "seed": args.seed, "source_sha256": digest,
                    "pipeline_sha256": ph, "holdout": bool(exclusions),
                    "prior_manifest_sha256": exclusions}
        chosen = set(selected)
        entries = [e for e in entries if e["start_page"] in chosen]
    rows = uesz_wordbank.deduplicate([
        uesz_wordbank.project(uesz.parse_entry(e, digest, args.source)) for e in entries])
    if args.audit_pages:
        predictions = [{"page": r["source"]["page_start"], "headword": r["headword"],
                        "homonym": r["homonym"],
                        "date": r["headword_date"]} for r in rows]
        prediction_path = args.work / "predictions.json"
        uesz.write_json(prediction_path, predictions)
        manifest["predictions_sha256"] = uesz.sha256(prediction_path)
        uesz.write_json(args.work / "manifest.json", manifest)
    else:
        with (args.work / "wordbank.jsonl").open("x", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"records": len(rows),
                      "senses": sum(len(r["senses"]) for r in rows),
                      "dated": sum(r["headword_date"]["status"] != "unknown" for r in rows),
                      "quarantined": sum(bool(r["quarantine_reasons"]) for r in rows),
                      "seconds": time.monotonic() - start}))


if __name__ == "__main__":
    main()
