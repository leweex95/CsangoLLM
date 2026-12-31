"""Build the public lexical monitoring snapshot; never read ignored research data."""

import argparse
import hashlib
import json
import shutil
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from csango_llm.linguistics.modern.concepts import inventory  # noqa: E402

REPO = "https://github.com/leweex95/CsangoLLM"
SEED = {
    "id": "c04",
    "name": "C04 · Self-authored Hungarian concept inventory",
    "url": REPO + "/blob/master/docs/work-packages/C04.md",
    "attribution": "CsangoLLM project",
    "license": "Self-authored project inventory",
    "redistribution_ref": "Owner-requested public dashboard; already-public seed",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 1000


def fields(row, required, optional=()):
    require(isinstance(row, dict), "expected object")
    require(set(required) <= row.keys() <= set(required) | set(optional),
            "unexpected or missing fields")


def normalized(s):
    return unicodedata.normalize("NFC", s).casefold().strip()


def records(value):
    require(isinstance(value, list), "expected record list")
    return value


def new_entry(ident, lemma, sense, pos, domain, source_id):
    return {
        "id": ident, "lemma": lemma, "sense": sense, "pos": pos, "domain": domain,
        "inventory_source": source_id, "dates": [], "attested": [], "synthetic": [],
    }


def snapshot(release=None):
    """Join only explicit stable sense IDs; spelling similarity is not evidence."""
    rows = {
        row["id"]: new_entry(row["id"], row["lemma"], row["sense"], row["pos"],
                             row["domain"], SEED["id"])
        for row in inventory()
    }
    sources = {SEED["id"]: SEED.copy()}
    approval = None
    if release is not None:
        fields(release, ("schema_version", "release_approval", "inventory_scope",
                         "sources", "inventory", "etymology", "attested", "synthetic"))
        require(release["schema_version"] == 1, "unsupported release version")
        approval = release["release_approval"]
        require(string(approval) and string(release["inventory_scope"]),
                "explicit release approval and scope required")
        for source in records(release["sources"]):
            fields(source, ("id", "name", "url", "attribution", "license",
                            "redistribution_ref"))
            require(all(string(v) for v in source.values()), "incomplete source rights")
            require(source["url"].startswith("https://"), "source URL must use HTTPS")
            require(source["id"] not in sources, "duplicate source ID")
            sources[source["id"]] = source

        def source_check(row):
            require(row["source_id"] in sources and row["source_id"] != SEED["id"],
                    "source must be separately cleared for the release")

        for row in records(release["inventory"]):
            fields(row, ("id", "lemma", "sense", "pos", "source_id"), ("domain",))
            require(all(string(v) for v in row.values()), "invalid inventory record")
            source_check(row)
            require(row["id"] not in rows, "duplicate inventory ID")
            rows[row["id"]] = new_entry(row["id"], row["lemma"], row["sense"],
                                         row["pos"], row.get("domain", "general"),
                                         row["source_id"])
        for kind in ("etymology", "attested", "synthetic"):
            seen = set()
            for item in records(release[kind]):
                common = ("entry_id", "source_id", "locator", "review_ref")
                if kind == "etymology":
                    fields(item, common + ("date_type", "lower", "upper", "qualifier",
                                            "origin", "scope"))
                    require(item["date_type"] in ("attestation", "estimate"), "bad date type")
                    require(item["scope"] in ("headword", "sense"), "bad date scope")
                    require(item["origin"] is None or string(item["origin"]), "bad origin")
                    low, high = item["lower"], item["upper"]
                    require(all(v is None or (type(v) is int and -10000 <= v <= 2100)
                                for v in (low, high)), "bad year")
                    q = item["qualifier"]
                    valid = (
                        (q == "exact" and low is not None and low == high)
                        or (q in ("range", "approximate") and low is not None
                            and high is not None and low <= high)
                        or (q == "before" and low is None and high is not None)
                        or (q == "after" and low is not None and high is None)
                    )
                    require(valid, "invalid date bounds or qualifier")
                elif kind == "attested":
                    fields(item, common + ("form", "settlement", "dialect", "semantic_review"))
                    require(item["dialect"] == "Northern Csángó"
                            and item["semantic_review"] == "accepted",
                            "attestation requires accepted Northern semantic evidence")
                    require(string(item["form"]) and string(item["settlement"]),
                            "form and settlement required")
                else:
                    fields(item, common + ("form", "romanian", "method", "status"))
                    require(item["method"] == "romanian_derived"
                            and item["status"] in ("proposed", "screened"),
                            "synthetic forms must remain proposed or screened")
                    require(string(item["form"]) and string(item["romanian"]),
                            "Romanian reference and proposed form required")
                require(all(string(item[k]) for k in common), "missing evidence reference")
                require(item["entry_id"] in rows, "unknown inventory sense ID")
                source_check(item)
                key = json.dumps(item, sort_keys=True, ensure_ascii=False)
                require(key not in seen, "duplicate evidence record")
                seen.add(key)
                rows[item["entry_id"]]["dates" if kind == "etymology" else kind].append(item)

    output = sorted(rows.values(), key=lambda r: (normalized(r["lemma"]), r["id"]))
    return {
        "schema_version": 1,
        "inventory_scope": (
            "C04 modern concept seed + " + release["inventory_scope"]
            if release else "C04 modern concept seed only"
        ),
        "release_approval": approval,
        "sources": list(sources.values()),
        "entries": output,
    }


def build(out, release_file=None, expected_sha=None):
    release = None
    if release_file is not None:
        raw = release_file.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected_sha, "release SHA-256 mismatch")
        release = json.loads(raw)
    data = snapshot(release)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "style.css", "dashboard.mjs", "app.mjs",
                 "research-summary.json"):
        shutil.copyfile(HERE / name, out / name)
    (out / ".nojekyll").touch()
    (out / "snapshot.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    print(f"Built {len(data['entries'])} inventory senses: {data['inventory_scope']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    # Only the explicitly reviewed, tracked public input is eligible for Pages.
    public = HERE / "public-release.json"
    checksum = HERE / "public-release.sha256"
    require(public.exists() == checksum.exists(), "release and checksum must coexist")
    build(args.out, public if public.exists() else None,
          checksum.read_text().strip() if checksum.exists() else None)


if __name__ == "__main__":
    main()

