"""Audit an existing private B02 export without emitting transcript text."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from .extract import CORE, candidates, sha

OFFICIAL = "https://nlp.nytud.hu/csango/lejegyzes.html"
GUIDE = "https://moma.nytud.hu/keresesi_utmutato.pdf"
MARKER = re.compile(r"\{(-1|\d+)\s+([^{}]*)\}", re.S)
SEED = "b02-audit-v1"


def rank(value: str) -> str:
    return hashlib.sha256((SEED + "\0" + value).encode()).hexdigest()


def sample_rows(rows: list[dict], count: int = 20) -> list[dict]:
    """Round-robin across document/respondent groups within a village."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["speaker_group"]].append(row)
    for group in groups.values():
        group.sort(key=lambda r: rank(r["id"]))
    order = sorted(groups, key=rank)
    result = []
    while order and len(result) < count:
        for key in order[:]:
            if len(result) == count:
                break
            result.append(groups[key].pop())
            if not groups[key]:
                order.remove(key)
    return result


def inspect_row(row: dict, parent: dict) -> dict:
    locator = row["source_locator"].rsplit("#nfc-codepoints=", 1)[1]
    start, end = map(int, locator.split("-"))
    raw = parent["raw"]
    markers = list(MARKER.finditer(raw))
    enclosing = [m for m in markers if m.start(2) <= start and end <= m.end(2)]
    intersecting = [m for m in markers if start < m.end() and end > m.start()]
    expected = enclosing[0].group(1) if enclosing else "1"
    expected_group = parent["document_group"] + ":respondent-" + expected
    boundary_ok = 0 <= start < end <= len(raw) and raw[start:end] == row["raw"]
    role_ok = (
        expected != "-1"
        and (not intersecting or bool(enclosing))
        and row["speaker_group"] == expected_group
    )
    return {
        "id": row["id"], "document_group": row["document_group"],
        "speaker_group": row["speaker_group"], "offsets_match": boundary_ok,
        "role_matches_source_convention": role_ok,
        "role_basis": "numbered" if enclosing else "unmarked-first",
        "annotation_flags": [
            label for label, pattern in (
                ("romanian", r"\(r\s"), ("overlap", r"[«»]"),
                ("unintelligible", r"@"), ("timing", r"●"),
                ("brace", r"[{}]"),
            ) if re.search(pattern, row["raw"])
        ],
    }


def boundary_check(row: dict, parent: dict) -> dict:
    """Check observable boundary cues independently of the segment splitter."""
    start, end = map(int, row["source_locator"].rsplit("#nfc-codepoints=", 1)[1].split("-"))
    raw = parent["raw"]
    markers = list(MARKER.finditer(raw))
    left = raw[:start]
    right = raw[end:]
    start_cue = (
        not left or left.endswith("\n") or left.rstrip().endswith((".", "!", "?"))
        or any(start == m.start(2) for m in markers)
    )
    end_cue = (
        not right or right.lstrip(" \t").startswith("\n")
        or (raw[:end].endswith((".", "!", "?")) and right[:1].isspace())
        or any(end == m.end(2) for m in markers)
    )
    return {"id": row["id"], "start_cue": start_cue, "end_cue": end_cue}


def village_metrics(records: list[dict]) -> dict:
    reasons: Counter = Counter()
    seen = set()
    for record in records:
        for part in record["segments"]:
            raw = record["raw"][part["start"]:part["end"]]
            if part["role"] != "speaker":
                reasons[part["role"]] += 1
            elif re.search(r"\(r\s", raw):
                reasons["romanian"] += 1
            elif re.search(r"[«»]", raw):
                reasons["overlap"] += 1
            elif "@" in raw:
                reasons["unintelligible"] += 1
            else:
                key = " ".join(raw.split()).casefold()
                if not key:
                    reasons["empty"] += 1
                elif key in seen:
                    reasons["duplicate"] += 1
                else:
                    seen.add(key)
    return {
        "documents": len(records),
        "tokens": sum(len(r["raw"].split()) for r in records),
        "segments": sum(len(r["segments"]) for r in records),
        "readable_layers": sum(bool(r["readable"]) for r in records),
        "unique_candidates_within_village": len(seen),
        "rejections": dict(reasons),
    }


def write_once(path: Path, content: bytes) -> None:
    if path.exists() and path.read_bytes() != content:
        raise ValueError(f"Existing audit artifact differs: {path.name}")
    if not path.exists():
        path.write_bytes(content)


def clean_rows(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Provide a timing-marker-free readable view while retaining source raw."""
    seen: dict[str, str] = {}
    cleaned = []
    rejected = []
    for row in rows:
        readable = " ".join(row["raw"].replace("●", "").split())
        key = readable.casefold()
        if not any(c.isalpha() for c in readable):
            rejected.append({"id": row["id"], "reason": "no_letters"})
        elif key in seen:
            rejected.append({"id": row["id"], "reason": "duplicate", "of": seen[key]})
        else:
            seen[key] = row["id"]
            cleaned.append({**row, "id": row["id"] + ":clean-v1",
                            "lineage": [*row["lineage"], row["id"]], "readable": readable})
    return cleaned, rejected


def audit(directory: Path) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    for name, digest in manifest["sha256"].items():
        if Path(name).name != name or sha((directory / name).read_bytes()) != digest:
            raise ValueError("Acquisition checksum mismatch")
    receipt = json.loads((directory / "utterance-manifest.json").read_text(encoding="utf-8"))
    for name, key in (("raw_moma.jsonl", "input_sha256"),
                      ("utterances_moma.jsonl", "output_sha256")):
        if sha((directory / name).read_bytes()) != receipt[key]:
            raise ValueError("Derived checksum mismatch")
    docs = [json.loads(s) for s in (directory / "raw_moma.jsonl").read_text(
        encoding="utf-8").splitlines()]
    rows = [json.loads(s) for s in (directory / "utterances_moma.jsonl").read_text(
        encoding="utf-8").splitlines()]
    parents = {r["id"]: r for r in docs}
    checks = []
    boundaries = []
    metrics = {}
    for village in sorted({r["settlement"] for r in docs}):
        village_docs = [r for r in docs if r["settlement"] == village]
        metrics[village] = village_metrics(village_docs)
        if village in CORE:
            chosen = sample_rows([r for r in rows if r["settlement"] == village])
            if len(chosen) != 20:
                raise ValueError("Insufficient core sample")
            checks.extend(inspect_row(r, parents[r["lineage"][0]]) for r in chosen)
            boundaries.extend(boundary_check(r, parents[r["lineage"][0]]) for r in chosen)
    sample = {
        "seed": SEED, "official_conventions": OFFICIAL, "checks": checks,
        "scope": "Structural source-role and offset audit; linguistic review remains open",
    }
    sample_data = json.dumps(sample, ensure_ascii=False, indent=2).encode()
    write_once(directory / "sample-audit.json", sample_data)
    boundary_data = json.dumps(boundaries, indent=2).encode()
    write_once(directory / "sample-boundaries-v1.json", boundary_data)
    cleaned, rejected = clean_rows(rows)
    clean_data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in cleaned).encode()
    write_once(directory / "cleaned_utterances_moma.jsonl", clean_data)
    files = {
        p.name: sha(p.read_bytes()) for p in sorted(directory.iterdir())
        if p.is_file() and p.name not in {
            "dataset-manifest.json", "dataset-manifest-v2.json", "dataset-manifest-v3.json"
        }
    }
    core_rows, review = candidates([r for r in docs if r["settlement"] in CORE])
    summary = {
        "version": "b02-research-v3", "rights_status": "unverified",
        "training_authorization": "unverified", "authorization_reference":
            manifest["authorization_reference"],
        "files_sha256": files, "village_metrics": metrics,
        "core_candidates": len(core_rows),
        "core_duplicate_links": len(review["duplicate_links"]),
        "sample_size": len(checks),
        "sample_offset_pass": sum(c["offsets_match"] for c in checks),
        "sample_role_convention_pass": sum(c["role_matches_source_convention"] for c in checks),
        "sample_annotation_flags": dict(Counter(f for c in checks for f in c["annotation_flags"])),
        "boundary_cues": {"start": sum(c["start_cue"] for c in boundaries),
                          "end": sum(c["end_cue"] for c in boundaries),
                          "scope": "punctuation, paragraph or role-marker cues only"},
        "cleaning": {"version": "timing-marker-removal-v1", "records": len(cleaned),
                     "rejections": dict(Counter(r["reason"] for r in rejected)),
                     "rejected_links": rejected, "sha256": sha(clean_data),
                     "readable_meaning": "timing markers removed; no linguistic normalization"},
        "normalized_utterance_layers_verified": 0, "validated_pairs": 0,
        "official_sources": [OFFICIAL, GUIDE],
    }
    write_once(directory / "dataset-manifest-v3.json",
               json.dumps(summary, ensure_ascii=False, indent=2).encode())
    return {k: v for k, v in summary.items() if k not in {"files_sha256", "cleaning"}} | {
        "cleaned_records": len(cleaned), "cleaning_rejections": len(rejected)
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    directory = args.directory.resolve()
    roots = [Path(tempfile.gettempdir()).resolve(), Path("artifacts").resolve()]
    if "LOCALAPPDATA" in os.environ:
        roots.append((Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve())
    if not any(directory.is_relative_to(root) for root in roots):
        cli.error("Use a permitted private data directory")
    print(json.dumps(audit(directory), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
