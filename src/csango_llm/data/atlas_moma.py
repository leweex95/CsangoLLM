"""Build a private atlas from the frozen B06 training lexical view only."""
import argparse
import hashlib
import json
import time
from pathlib import Path

from .connectors.moma.extract import candidates as extract_candidates
from .connectors.moma.extract import parse
from .lexical_atlas import build, norm, tokens


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def run(root, output, authorization):
    started = time.monotonic()
    if not authorization.strip() or not output.resolve().is_relative_to(root.resolve()):
        raise ValueError("Authorization and a private output under the research root are required")
    review = root / "b06-research-v2"
    manifest = json.loads((review / "manifest.json").read_text(encoding="utf-8-sig"))
    lexical = review / "train_lexical_review.jsonl"
    if digest(lexical) != manifest["output_sha256"][lexical.name]:
        raise ValueError("Training lexical checksum mismatch")
    source = root / "b04-research-v3"
    if digest(source / "manifest.json") != manifest["b04_manifest_sha256"]:
        raise ValueError("Source manifest checksum mismatch")
    sm = json.loads((source / "manifest.json").read_text(encoding="utf-8-sig"))
    key = "train/candidates.jsonl"
    if digest(source / key) != sm["sha256"][key]:
        raise ValueError("Training candidate checksum mismatch")
    candidates = {}
    for r in read(source / key):
        if r["split"] != "train":
            raise ValueError("Unexpected split")
        candidates[r["id"]] = r

    def observations():
        for entry in read(lexical):
            form = entry["observed_form"]
            for o in entry["occurrences"]:
                r = candidates[o["candidate_id"]]
                if o["split"] != "train" or r["record_id"] != o["parent_id"]:
                    raise ValueError("Training provenance mismatch")
                if r["settlement"] != o["village"] or r["cs_text"][o["start"]:o["end"]] != form:
                    raise ValueError("Token provenance mismatch")
                yield dict(id=f'{r["id"]}:{o["start"]}', form=form, village=o["village"],
                           source=r["source_id"], document=r["document_group"],
                           context=r["cs_text"], sense_id="surface:" + norm(form),
                           sense=norm(form), split="train", quarantined=False,
                           speaker_hash=(hashlib.sha256(r["speaker_group"].encode()).hexdigest()
                                         if r.get("speaker_group") else None),
                           locator=r["source_locator"], flags=r["flags"])

        # These documents were excluded from the core B07 split by construction.
        # Keep them explicitly unpartitioned and outside any training export.
        original = json.loads((root / "manifest.json").read_text(encoding="utf-8-sig"))
        for village, folder in (("Balusest", "m4_74"), ("Ploszkucény", "m4_43"),
                                ("Tráján", "m4_67")):
            for name, expected in sorted(original["sha256"].items()):
                if not name.startswith(folder + "_") or name.endswith("_simp.html"):
                    continue
                if not name.endswith(".html") or "/" in name or "\\" in name:
                    raise ValueError("Invalid source filename")
                path = root / name
                if digest(path) != expected:
                    raise ValueError("Secondary source checksum mismatch")
                doc = name.removesuffix(".html")
                source_village = "Tráján (Újfalu)" if village == "Tráján" else village
                record = parse(path.read_bytes(), source_village, f"{folder}/{doc}/index.html")
                cleaned, _ = extract_candidates([record])
                for segment in cleaned:
                    for form, start, _end in tokens(segment["clean"]):
                        yield dict(id=f'{segment["id"]}:{start}', form=form, village=village,
                                   source="moma", document=record["document_group"],
                                   context=segment["clean"], sense_id="surface:" + norm(form),
                                   sense=norm(form), split="research", quarantined=False,
                                   locator=segment["source_locator"], flags=["unreviewed"])

    data = build(observations(), allow_research=True)
    data["input_sha256"] = digest(lexical)
    data["authorization"] = authorization
    data["scope"] = ("Frozen training view plus separate unpartitioned noncore research; "
                     "surface groups, senses and translations unverified")
    data["gpu_seconds"] = 0
    data["paid_api_calls"] = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return {"groups": len(data["entries"]), "tokens": sum(data["totals"].values()),
            "village_tokens": data["totals"],
            "runtime_seconds": round(time.monotonic() - started, 3)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--authorization", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(run(a.root, a.output, a.authorization), ensure_ascii=False))


if __name__ == "__main__":
    main()
