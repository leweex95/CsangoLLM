"""Private adapter for the C02 grouped JSONL handoff. No public export."""

import hashlib
import json
import unicodedata

from build import new_entry, require, snapshot


def identity(*parts):
    encoded = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def convert_date(raw, scope, source_id, locator):
    if not raw or raw.get("status") == "unknown":
        return None
    status = raw.get("status")
    require(status in ("documented", "estimated"), "unknown C02 date status")
    year, lo, hi = (raw.get(k) for k in ("year", "year_min", "year_max"))
    require(all(v is None or type(v) is int for v in (year, lo, hi)), "invalid C02 year")
    require(lo is None or hi is None or lo <= hi, "reversed C02 bounds")
    require(
        year is None or ((lo is None or lo <= year) and (hi is None or year <= hi)),
        "C02 year outside bounds",
    )
    q = raw.get("qualifier")
    if q == "approximate":
        if lo is None or hi is None:
            lo = hi = year
        if lo is None:
            return None
        qualifier = "approximate"
    elif q not in (None, "exact", "range", "before", "after"):
        raise ValueError("unrecognized C02 date qualifier")
    elif lo is not None and hi is not None:
        qualifier = "exact" if lo == hi else "range"
    elif lo is not None:
        hi, qualifier = None, "after"
        lo -= 1  # C02 anchors are inclusive; explorer open bounds are exclusive.
    elif hi is not None:
        lo, qualifier = None, "before"
        hi += 1
    elif year is not None:
        lo = hi = year
        qualifier = "exact" if q == "exact" else "approximate"
    else:
        return None
    confidence = raw.get("confidence", "unknown")
    require(confidence in ("high", "medium", "low", "unknown"), "invalid C02 confidence")
    return {
        "date_type": "attestation" if status == "documented" else "estimate",
        "scope": scope,
        "lower": lo,
        "upper": hi,
        "qualifier": qualifier,
        "confidence": confidence,
        "source_id": source_id,
        "locator": locator,
        "review_ref": "C02 import; source evidence, not independent review",
    }


def load_c02(path, expected_sha, research_ref):
    require(
        isinstance(research_ref, str) and research_ref.strip(), "research authorization required"
    )
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected_sha, "C02 input SHA-256 mismatch")
    data = snapshot(private=True)
    data["entries"] = []
    data["sources"] = []
    data["inventory_scope"] = "Authorized C02 import (private)"
    sources, ids = {}, set()
    skipped = 0

    def quarantined(row):
        reasons = row.get("quarantine_reasons", [])
        require(isinstance(reasons, list), "C02 quarantine_reasons must be a list")
        return bool(reasons)

    for line_no, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            group = json.loads(line)
            require(group.get("language") == "hu", "C02 language must be hu")
            lemma = group.get("headword")
            require(isinstance(lemma, str) and lemma.strip(), "C02 headword required")
            lemma = unicodedata.normalize("NFC", lemma)
            require(isinstance(group.get("records"), list), "C02 records required")
            for record in group["records"]:
                if quarantined(record):
                    skipped += 1
                    continue
                rid, homonym = record.get("id"), record.get("homonym")
                require(isinstance(rid, (str, int)) and str(rid), "C02 source record id required")
                senses = record.get("senses", [])
                require(isinstance(senses, list), "C02 senses must be a list")
                for sense in senses or [None]:
                    if sense is not None and quarantined(sense):
                        skipped += 1
                        continue
                    src = (sense or {}).get("source", record.get("source"))
                    require(isinstance(src, dict), "C02 source object required")
                    sha, license_, locator = (src.get(k) for k in ("sha256", "license", "locator"))
                    require(
                        isinstance(sha, str)
                        and len(sha) == 64
                        and all(c in "0123456789abcdef" for c in sha),
                        "C02 source SHA-256 required",
                    )
                    require(
                        isinstance(license_, str)
                        and license_.strip()
                        and isinstance(locator, str)
                        and locator.strip(),
                        "C02 license and locator required",
                    )
                    sid = "c02-" + identity(sha, license_)
                    if sid not in sources:
                        url = src.get("url") or ""
                        require(
                            isinstance(url, str) and (not url or url.startswith("https://")),
                            "C02 source URL must be HTTPS",
                        )
                        sources[sid] = {
                            "id": sid,
                            "name": src.get("name") or "C02 source " + sha[:12],
                            "url": url,
                            "license": license_,
                            "attribution": "C02 source",
                            "research_ref": research_ref + " · SHA-256 " + sha,
                        }
                    sense_id = sense.get("id") if sense else None
                    if sense is not None:
                        require(
                            isinstance(sense_id, (str, int)) and str(sense_id),
                            "C02 source sense id required",
                        )
                        gloss = sense.get("sense") or sense.get("gloss")
                        require(
                            isinstance(gloss, str) and gloss.strip(), "C02 sense gloss required"
                        )
                    else:
                        gloss = "Unspecified sense"
                    ident = "c02-" + identity(sha, rid, homonym, sense_id)
                    require(ident not in ids, "duplicate C02 lexical identity")
                    ids.add(ident)
                    entry = new_entry(
                        ident, lemma, gloss, (sense or {}).get("pos", "unknown"), "general", sid
                    )
                    entry["origin"] = (sense or {}).get("origin", record.get("origin"))
                    require(
                        entry["origin"] is None or isinstance(entry["origin"], str),
                        "invalid C02 origin",
                    )
                    entry["c02"] = {
                        "record_id": rid,
                        "homonym": homonym,
                        "sense_id": sense_id,
                        "source_sha256": sha,
                        "locator": locator,
                    }
                    for date, scope in (
                        (record.get("headword_date"), "headword"),
                        ((sense or {}).get("date", (sense or {}).get("sense_date")), "sense"),
                    ):
                        converted = convert_date(date, scope, sid, locator)
                        if converted:
                            converted["origin"] = entry["origin"]
                            entry["dates"].append(converted)
                    data["entries"].append(entry)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ValueError(f"C02 line {line_no}: {exc}") from exc
    data["sources"] = list(sources.values())
    data["quarantined_count"] = skipped
    return data
