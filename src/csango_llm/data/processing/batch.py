"""Bounded, disjoint B05 training-only batch using the local pilot runner."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from .pairs import VILLAGES, pilot, sample, training_rows


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def select_batch(
    rows: list[dict], prior: bytes, quarantine: bytes, *, prior_sha256: str,
    quarantine_sha256: str, assignment_sha256: str, size: int = 20, seed: int = 43,
) -> tuple[list[str], dict]:
    """Verify prior evidence and select a distinct stratified training batch."""
    if digest(prior) != prior_sha256 or digest(quarantine) != quarantine_sha256:
        raise ValueError("exclusion checksum differs")
    excluded = json.loads(quarantine)
    if excluded["assignment_sha256"] != assignment_sha256:
        raise ValueError("quarantine assignment differs")
    quarantined = set(excluded["excluded_ids"])
    if not quarantined or any(not isinstance(i, str) or not i for i in quarantined):
        raise ValueError("invalid quarantine IDs")
    if not 3 <= size <= 50:
        raise ValueError("batch size must be between 3 and 50")
    if any(r["split"] != "train" or r["settlement"] not in VILLAGES for r in rows):
        raise ValueError("non-training candidate")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("duplicate candidate")
    previous = [json.loads(line) for line in prior.splitlines() if line.strip()]
    ids = {e["candidate_id"] for e in previous}
    if not ids or len(ids) != len(previous) or not ids <= by_id.keys():
        raise ValueError("invalid prior candidate IDs")
    for entry in previous:
        row = by_id[entry["candidate_id"]]
        if entry["split"] != "train" or any(
            entry[k] != row[k] for k in ("record_id", "group_id", "cs_raw", "cs_text", "lineage")
        ):
            raise ValueError("prior provenance differs")

    def blocked(row: dict) -> bool:
        references = [row["id"], row["record_id"], *row["lineage"]]
        return any(ref == q or ref.startswith(q + ":") for ref in references for q in quarantined)

    eligible = [r for r in rows if r["id"] not in ids and not blocked(r)]
    selected = [r["id"] for r in sample(eligible, size=size, seed=seed)]
    evidence = {
        "selection_version": 1, "selection_seed": seed, "prior_sha256": prior_sha256,
        "quarantine_sha256": quarantine_sha256, "assignment_sha256": assignment_sha256,
        "prior_count": len(ids), "eligible_count": len(eligible),
        "selected_ids_sha256": digest(json.dumps(selected, ensure_ascii=False).encode()),
    }
    return selected, evidence


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("b04", "prior", "quarantine", "server", "model", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("manifest-sha256", "prior-sha256", "quarantine-sha256",
                 "assignment-sha256", "authorization"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--size", type=int, default=20)
    parser.add_argument("--moma-editorial-brackets", action="store_true")
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be in private research storage")
    selected = select_batch(
        training_rows(args.b04, args.manifest_sha256), args.prior.read_bytes(),
        args.quarantine.read_bytes(), prior_sha256=args.prior_sha256,
        quarantine_sha256=args.quarantine_sha256, assignment_sha256=args.assignment_sha256,
        size=args.size,
    )
    report = pilot(
        args.b04, args.manifest_sha256, args.server, args.model, args.output, args.authorization,
        moma_editorial_brackets=args.moma_editorial_brackets, selection=selected,
    )
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
