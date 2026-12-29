"""Deterministic, dependency-free translation metrics for the bounded PoC."""

import re
import unicodedata
from collections import Counter


def normalize(text: str) -> str:
    """Canonical Unicode and whitespace only; preserve case and punctuation."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def _words(text: str) -> list[str]:
    return re.findall(r"\w+|[^\w\s]", normalize(text), flags=re.UNICODE)


def _grams(seq: list[str] | str, n: int) -> Counter[tuple[str, ...]]:
    return Counter(tuple(seq[i : i + n]) for i in range(len(seq) - n + 1))


def chrf_pp(predictions: list[str], references: list[str]) -> float:
    """Corpus chrF++: char 1..6, word 1..2, beta=2, effective orders."""
    if len(predictions) != len(references):
        raise ValueError("unpaired predictions")
    totals = [[0, 0, 0] for _ in range(8)]
    for hyp, ref in zip(predictions, references, strict=True):
        hc, rc = normalize(hyp).replace(" ", ""), normalize(ref).replace(" ", "")
        for index, (h, r, n) in enumerate(
            [(hc, rc, n) for n in range(1, 7)]
            + [(_words(hyp), _words(ref), n) for n in range(1, 3)]
        ):
            hg, rg = _grams(h, n), _grams(r, n)
            totals[index][0] += sum((hg & rg).values())
            totals[index][1] += sum(hg.values())
            totals[index][2] += sum(rg.values())
    valid = [(m / h, m / r) for m, h, r in totals if h and r]
    if not valid:
        return 0.0
    p = sum(x for x, _ in valid) / len(valid)
    r = sum(y for _, y in valid) / len(valid)
    return 100 * 5 * p * r / (4 * p + r) if p + r else 0.0


def _distance(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def _ter_edits(hyp: list[str], ref: list[str]) -> int:
    # Greedy TER: move a contiguous matching block when its edit reduction
    # exceeds the cost of one shift. Deterministic tie breaking.
    shifts = 0
    distance = _distance(hyp, ref)
    while distance > 1:
        best, best_distance = hyp, distance
        for start in range(len(hyp)):
            for end in range(start + 1, min(len(hyp), start + 10) + 1):
                block = hyp[start:end]
                if not any(
                    ref[k : k + len(block)] == block for k in range(len(ref) - len(block) + 1)
                ):
                    continue
                rest = hyp[:start] + hyp[end:]
                for pos in range(len(rest) + 1):
                    if abs(pos - start) > 50:
                        continue
                    candidate = rest[:pos] + block + rest[pos:]
                    d = _distance(candidate, ref)
                    if d < best_distance:
                        best, best_distance = candidate, d
        if best_distance >= distance:
            break
        hyp, distance = best, best_distance
        shifts += 1
    return shifts + distance


def ter(predictions: list[str], references: list[str]) -> float:
    """Case-sensitive TER with greedy matching block shifts, percent of reference words."""
    if len(predictions) != len(references):
        raise ValueError("unpaired predictions")
    pairs = [(_words(h), _words(r)) for h, r in zip(predictions, references, strict=True)]
    edits = sum(_ter_edits(h, r) for h, r in pairs)
    length = sum(len(r) for _, r in pairs)
    if not length:
        raise ValueError("TER requires reference tokens")
    return 100 * edits / length


ERRORS = frozenset(
    {
        "omission",
        "addition",
        "meaning_change",
        "lexical",
        "grammar",
        "dialect_uncertain",
        "format",
        "refusal",
        "timeout",
        "model_error",
    }
)


def assessment(semantic: int | None, errors: list[str]) -> dict[str, object]:
    """Human rubric: 0 lost, 1 partial, 2 preserved; None means unreviewed."""
    if semantic is not None and (type(semantic) is not int or semantic not in (0, 1, 2)):
        raise ValueError("semantic score must be 0, 1, 2 or null")
    if set(errors) - ERRORS or len(errors) != len(set(errors)):
        raise ValueError("invalid error categories")
    return {"semantic": semantic, "errors": sorted(errors)}
