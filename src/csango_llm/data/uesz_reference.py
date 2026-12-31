"""Conservative PDF-text diagnostic references, not independent certification."""
import re

UNKNOWN = object()


def reference(text: str) -> tuple:
    """Return machine-derived headword, year and origin or UNKNOWN.

    The caller must record shared boundary selection and excluded cases.
    """
    first = text.splitlines()[0].strip() if text.strip() else ""
    head = re.split(r"\s+(?=[A■J×→]|Sz:)", first, maxsplit=1)[0].strip()
    if not head or len(head.split()) > 3:
        head = UNKNOWN
    flat = " ".join(text.split())
    sections = re.split(r"(?<!\w)(A:|J:|Sz:|■|⌂)", flat)
    a = [sections[i+1] for i in range(1, len(sections)-1, 2) if sections[i] == "A:"]
    year = None if not a else UNKNOWN
    if len(a) == 1 and not re.search(r"[?†\[–]", a[0]):
        dates = re.findall(r"(?<!\d)([12]\d{3})(?!\d)", a[0])
        parts = a[0].split(";")
        if dates and all(re.match(r"\s*[12]\d{3}\b", part) for part in parts):
            year = min(map(int, dates))
    origins = [sections[i+1] for i in range(1, len(sections)-1, 2) if sections[i] == "■"]
    origin = None if not origins else UNKNOWN
    if len(origins) == 1:
        s = origins[0].strip().lower()
        for prefix, label in (("örökség", "inherited"), ("összetett szó", "compound"),
                              ("származékszó", "derivation"), ("onomatopoetikus", "onomatopoeia")):
            if s.startswith(prefix):
                origin = label
        borrowing = (r"^(?:(?:német|latin|román|szláv|szlovák|török|olasz|francia|angol|"
                     r"orosz|jiddis|görög)(?: eredetű)? )?jövevényszó\b")
        if re.match(borrowing, s):
            origin = "borrowing"
    return head, year, origin
