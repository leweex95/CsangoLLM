"""Run an aggregate-only PDF-text diagnostic with shared parser boundaries."""
import argparse
import collections
import importlib
import json
from pathlib import Path

from csango_llm.data.uesz import index_pdf, is_entry_heading, parse_entry, stratified
from csango_llm.data.uesz_reference import UNKNOWN, reference


def audit(pdf: Path, work: Path, prior: dict, seed: int = 812943) -> dict:
    pymupdf = importlib.import_module("pymupdf")

    entries, digest = index_pdf(pdf, work)
    if digest != prior["source_sha256"]:
        raise ValueError("prior manifest belongs to another PDF")
    excluded = set(prior["excluded_prior_ordinals"]) | {r["ordinal"] for r in prior["fresh"]}
    sample = stratified([e for e in entries if e["ordinal"] not in excluded], 50, seed)
    positions = {}
    metrics = {f: collections.Counter() for f in ("headword", "earliest_year", "origin_class")}
    with pymupdf.open(pdf) as doc:
        for p, page in enumerate(doc):
            spans = [s for b in page.get_text("dict", sort=True)["blocks"]
                     for line in b.get("lines", []) for s in line["spans"]
                     if 35 <= s["bbox"][1] <= page.rect.height - 35]
            simple = [{"font": s["font"], "text": s["text"]} for s in spans]
            indices = [i for i in range(len(simple)) if is_entry_heading(simple, i)]
            page_entries = [e for e in entries if e["start_page"] == p + 1]
            if len(indices) != len(page_entries):
                raise ValueError("inconsistent page boundaries")
            for entry, i in zip(page_entries, indices, strict=True):
                positions[entry["ordinal"]] = (p, spans[i]["bbox"][1])
        for entry in sample:
            i = entry["ordinal"]
            p, y = positions[i]
            np, ny = positions.get(i + 1, (len(doc), 35))
            chunks = []
            for page_no in range(p, min(np + 1, len(doc))):
                page = doc[page_no]
                top = max(35, y - 1) if page_no == p else 35
                bottom = (min(page.rect.height - 35, ny - 1)
                          if page_no == np else page.rect.height - 35)
                if bottom > top:
                    chunks.append(page.get_text("text", clip=pymupdf.Rect(35, top, 565, bottom),
                                                sort=True))
            refs = reference("\n".join(chunks))
            result = parse_entry(entry, digest, "local")
            preds = (result["headword_raw"], result["earliest_reported_year"],
                     result["inferred"]["origin_class"])
            for field, ref, pred in zip(metrics, refs, preds, strict=True):
                c = metrics[field]
                c["predicted_present"] += pred is not None
                if ref is UNKNOWN:
                    c["unscorable"] += 1
                elif pred == ref:
                    c["tp" if ref is not None else "tn"] += 1
                else:
                    c["fp"] += pred is not None
                    c["fn"] += ref is not None
    fields = {}
    for field, c in metrics.items():
        tp, fp, fn = (c[k] for k in ("tp", "fp", "fn"))
        fields[field] = dict(c) | {"precision": tp/(tp+fp) if tp+fp else None,
                                  "recall": tp/(tp+fn) if tp+fn else None,
                                  "scored": 50-c["unscorable"]}
    return {"sample": 50, "seed": seed, "excluded": len(excluded), "source_sha256": digest,
            "reference": "automated PDF text; shared boundaries; no independent visual review",
            "formal_gate_pass": False, "fields": fields}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("prior_manifest", type=Path)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    prior = json.loads(args.prior_manifest.read_text(encoding="utf-8"))
    print(json.dumps(audit(args.pdf, args.work, prior)))


if __name__ == "__main__":
    main()
