"""Conservative segmentation over source code-point offsets (exclusive end)."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    flags: tuple[str, ...]
    rejection: str | None = None


def segment(raw: str, annotations: list[dict]) -> list[Span]:
    """Use annotated turns first; split only at terminal punctuation plus whitespace.

    Unknown annotations are retained as uncertainty. Unannotated gaps are never
    inferred to be respondent speech. Offsets always refer to the untouched raw.
    """
    turns: list[dict] = []
    for original in annotations:
        part = dict(original)
        tags = {t.strip().casefold() for t in (part["annotation"] or "").split("|")}
        if "continuation" in tags:
            if not turns:
                raise ValueError("continuation without preceding turn")
            prior = turns[-1]
            prior_tags = {t.strip().casefold() for t in (prior["annotation"] or "").split("|")}
            prior_roles = {t for t in prior_tags if t.startswith("source role ")}
            next_roles = {t for t in tags if t.startswith("source role ")}
            if (prior["role"] != part["role"] or prior_roles != next_roles
                    or not 0 <= prior["end"] <= part["start"] <= part["end"] <= len(raw)
                    or raw[prior["end"]:part["start"]].strip()):
                raise ValueError("incompatible continuation")
            prior["end"] = part["end"]
            prior["annotation"] = "|".join(sorted((prior_tags | tags) - {"", "continuation"}))
        else:
            turns.append(part)
    result = []
    previous = 0
    for part in turns:
        start, end = part["start"], part["end"]
        if not previous <= start <= end <= len(raw):
            raise ValueError("unordered, overlapping or out-of-range segments")
        if raw[previous:start].strip():
            result.append(Span(previous, start, (), "unannotated"))
        previous = end
        annotation = (part["annotation"] or "").casefold()
        tags = {tag.strip() for tag in annotation.split("|") if tag.strip()}
        flags = tuple(sorted(tags & {"code_switch", "uncertain"}))
        reason = None
        if part["role"] != "speaker":
            reason = "interviewer" if part["role"] == "interviewer" else "unknown_role"
        elif "romanian_only" in tags:
            reason = "romanian_only"
        elif "inaudible" in tags or "unclear" in tags:
            reason = "unclear"
        elif "broken" in tags:
            reason = "broken"
        # MoMa's simplified layer may retain explicit source markers. A mixed
        # Romanian span stays intact for review; a loanword alone is no marker.
        text = raw[start:end].strip()
        if not reason and re.fullmatch(r"\(r\s+[^()]+\)", text, re.IGNORECASE):
            reason = "romanian_only"
        if not reason and ("«" in text or "»" in text or "@" in text):
            reason = "unclear"
        if not reason and re.search(r"\(r\s+[^()]+\)", text, re.IGNORECASE):
            flags = tuple(sorted(set(flags) | {"code_switch", "uncertain"}))
        known = {"code_switch", "uncertain", "romanian_only", "inaudible", "unclear", "broken",
                 "unmarked source convention"}
        if any(t not in known and not re.fullmatch(r"source role -?\d+", t) for t in tags):
            flags = tuple(sorted(set(flags) | {"uncertain"}))
        if reason:
            result.append(Span(start, end, flags, reason))
            continue
        if not raw[start:end].strip():
            result.append(Span(start, end, flags, "empty"))
            continue
        cursor = start
        # Avoid splitting common short Hungarian abbreviations and decimal numbers.
        for match in re.finditer(r"[.!?]+[\"»”’)]*(?=\s+|$)", raw[start:end]):
            stop = start + match.end()
            prefix = raw[cursor:stop]
            if re.search(r"\b(?:dr|prof|pl|stb|kb|ún)\.$", prefix, re.IGNORECASE):
                continue
            _append(result, raw, cursor, stop, flags)
            cursor = stop
        _append(result, raw, cursor, end, flags)
    if raw[previous:].strip():
        result.append(Span(previous, len(raw), (), "unannotated"))
    if not result:
        result.append(Span(0, len(raw), (), "empty"))
    return result


def _append(out: list[Span], raw: str, start: int, end: int, flags: tuple[str, ...]) -> None:
    while start < end and raw[start].isspace():
        start += 1
    while end > start and raw[end - 1].isspace():
        end -= 1
    if start < end:
        out.append(Span(start, end, flags))
