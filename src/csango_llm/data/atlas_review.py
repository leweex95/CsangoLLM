"""Apply a local review ledger to a private atlas and export approved mappings."""
import argparse
import hashlib
import json
from pathlib import Path

from .lexical_atlas import build


def apply(snapshot, decisions):
    rows = {r["id"]: dict(r, sense_id=e["id"]) for e in snapshot["entries"]
            for r in e["observations"]}
    approvals = {}
    audit = []

    def members(group):
        return [r for r in rows.values() if r["sense_id"] == group]

    for d in decisions:
        if not all(isinstance(d.get(k), str) and d[k].strip()
                   for k in ("action", "reviewer", "rationale", "reference")):
            raise ValueError("Review action and provenance required")
        action, group = d["action"], d.get("group")
        current = members(group)
        if not current:
            raise ValueError("Unknown group")
        if action in ("approve", "override"):
            form = d.get("form")
            if form not in {r["form"] for r in current}:
                raise ValueError("Canonical form must be attested in the group")
            approvals[group] = form
        elif action == "reject":
            approvals.pop(group, None)
        elif action == "annotate":
            fields = ("sense", "hu", "ro", "pos")
            if not all(isinstance(d.get(k), str) and d[k].strip() for k in fields):
                raise ValueError("Sense, Hungarian, Romanian and POS annotations required")
            for r in current:
                r.update({k: d[k] for k in fields})
        elif action == "merge":
            other = d.get("other")
            if other == group or not members(other):
                raise ValueError("Invalid merge group")
            for r in members(other):
                r["sense_id"] = group
            approvals.pop(group, None)
            approvals.pop(other, None)
        elif action == "split":
            new = d.get("new_group")
            ids = d.get("observations")
            if not isinstance(new, str) or not new or members(new) or not isinstance(ids, list):
                raise ValueError("Invalid split")
            selected = set(ids)
            if not selected or not selected < {r["id"] for r in current}:
                raise ValueError("Split must select a proper subset")
            for ident in selected:
                rows[ident]["sense_id"] = new
            approvals.pop(group, None)
        else:
            raise ValueError("Unknown review action")
        audit.append(d)

    result = build(rows.values(), allow_research=True)
    for e in result["entries"]:
        if e["id"] in approvals:
            e["canonical"] = approvals[e["id"]]
            e["status"] = "approved"
    mappings = [{"group": e["id"], "status": "approved",
                 "use": "research review; training requires separate authorization",
                 "canonical": e["canonical"],
                 "forms": [v["form"] for v in e["variants"]]}
                for e in result["entries"] if e["id"] in approvals]
    return {"schema_version": 1, "atlas": result, "decisions": audit,
            "approved_normalizations": mappings}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("ledger", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    if a.output.exists() or not a.output.resolve().is_relative_to(a.snapshot.resolve().parent):
        p.error("Use a new output in the private snapshot directory")
    raw = a.snapshot.read_bytes()
    decisions = [json.loads(s) for s in a.ledger.read_text(encoding="utf-8-sig").splitlines()
                 if s.strip()]
    result = apply(json.loads(raw), decisions)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    a.output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
