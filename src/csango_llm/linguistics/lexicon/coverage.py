"""Summarize explicit alignment evidence against a prefiltered train inventory."""
from collections import Counter

STATES = ("inferred", "documented", "independently_verified")


def coverage(inventory: list[dict], mappings: list[dict]) -> dict:
    """Count forms and token occurrences separately. Caller must bind train provenance.

    Documentation and independent review references are supplied by the steward.
    This function checks their presence and never establishes linguistic truth.
    """
    frequencies = {}
    for row in inventory:
        form, count = row["observed_form"], row["frequency"]
        if not isinstance(form, str) or not form or type(count) is not int or count < 1:
            raise ValueError("invalid inventory row")
        if form in frequencies:
            raise ValueError("duplicate observed form")
        frequencies[form] = count
    states = {}
    for row in mappings:
        form, state = row["observed_form"], row["status"]
        if form not in frequencies or state not in STATES:
            raise ValueError("unknown form or evidence status")
        if not row.get("hungarian_equivalence") or not row.get("evidence_ref"):
            raise ValueError("equivalence and evidence reference required")
        if state == "independently_verified" and not row.get("independent_review_ref"):
            raise ValueError("independent review reference required")
        if STATES.index(state) > STATES.index(states.get(form, "inferred")) or form not in states:
            states[form] = state
    counts = Counter(states.values())
    return {
        "forms": len(frequencies), "tokens": sum(frequencies.values()),
        "by_status": {s: {"forms": counts[s],
                          "tokens": sum(frequencies[f] for f, v in states.items() if v == s)}
                      for s in STATES},
        "unmapped_forms": len(frequencies) - len(states),
        "top_100_tokens": sum(sorted(frequencies.values(), reverse=True)[:100]),
    }
