"""Discover MoMa interview links and optionally retain a bounded private export."""

import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://lejegyzes.moma.nytud.hu/"
VILLAGES = {"Jugán": "m4_71", "Kelgyest": "m4_68", "Szabófalva": "m4_69"}
MAX_BYTES = 2_000_000
_last_request = 0.0


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(path: str) -> bytes:
    """Fetch only known public index or linked interview paths, without redirects."""
    if not re.fullmatch(
        r"m4_(?:71|68|69)/(?:index\.html|m4_(?:71|68|69)_\d{2}/index(?:_simp)?\.html)",
        path,
    ):
        raise ValueError("Unexpected MoMa path")
    global _last_request
    time.sleep(max(0.0, 1.0 - (time.monotonic() - _last_request)))
    _last_request = time.monotonic()
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(BASE + path, timeout=20) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Response exceeds size limit")
    return data


def discover(get: Callable[[str], bytes] = fetch) -> dict[str, list[str]]:
    """Read village indexes; follow only links explicitly present in each index."""
    result = {}
    for village, folder in VILLAGES.items():
        index = get(f"{folder}/index.html").decode("utf-8-sig")
        links = re.findall(r"winOpen\('([^']+/index\.html)'\)", index)
        valid = [p for p in links if re.fullmatch(rf"{folder}_\d{{2}}/index\.html", p)]
        if not valid or len(valid) != len(links):
            raise ValueError(f"Unrecognized interview index for {village}")
        result[village] = list(dict.fromkeys(f"{folder}/{p}" for p in valid))
    return result


class Transcript(HTMLParser):
    """Extract paragraph text; original HTML remains the authoritative annotation layer."""

    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.paragraph: list[str] | None = None
        self.paragraphs: list[str] = []
        self.found = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "div":
            if self.depth:
                self.depth += 1
            elif dict(attrs).get("id") == "hkszoveg":
                self.depth = 1
                self.found = True
        if self.depth and tag == "p":
            self.paragraph = []
        if self.paragraph is not None and tag == "br":
            self.paragraph.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self.paragraph is not None:
            text = "".join(self.paragraph).strip()
            if text:
                self.paragraphs.append(text)
            self.paragraph = None
        if tag == "div" and self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.paragraph is not None:
            self.paragraph.append(data)


def parse_document(data: bytes, village: str, path: str) -> dict:
    parser = Transcript()
    parser.feed(data.decode("utf-8-sig"))
    if not parser.found or not parser.paragraphs:
        raise ValueError("Missing transcript container or paragraphs")
    return {
        "document_group": path.split("/")[1],
        "speaker_group": None,
        "speaker_role": "unverified",
        "village": village,
        "source_url": BASE + path,
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "provenance_type": "attested",
        "rights_status": "unverified",
        "training_authorization": "unverified",
        "paragraphs": parser.paragraphs,
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--limit", type=int, default=3, help="Maximum interviews, 1–13")
    cli.add_argument("--output", type=Path, help="New directory under artifacts/")
    cli.add_argument("--internal-research", action="store_true",
                     help="Use the owner-authorized internal research policy")
    cli.add_argument("--collection-authorized", action="store_true")
    cli.add_argument("--storage-authorized", action="store_true")
    cli.add_argument("--authorization-reference", help="Private permission receipt reference")
    args = cli.parse_args()
    if not 1 <= args.limit <= 13:
        cli.error("--limit must be between 1 and 13")
    if args.output and not (args.internal_research or (
        args.collection_authorized and args.storage_authorized and args.authorization_reference
    )):
        cli.error("Select internal research or provide collection and storage authorization")
    output = args.output.resolve() if args.output else None
    if output and not output.is_relative_to(Path("artifacts").resolve()):
        cli.error("Output must be under artifacts/")
    if output and output.exists():
        cli.error("Output directory must not already exist")
    start = time.monotonic()
    indexes = discover()
    report: dict = {"index_counts": {v: len(p) for v, p in indexes.items()},
                    "rights_status": "unverified", "documents": 0}
    if output:
        output.mkdir(parents=True)
        records = []
        for village, paths in indexes.items():
            for path in paths:
                if len(records) >= args.limit:
                    break
                data = fetch(path)
                record = parse_document(data, village, path)
                filename = path.split("/")[1] + ".html"
                (output / filename).write_bytes(data)
                record["original_html"] = filename
                records.append(record)
        encoded = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records).encode()
        (output / "interviews.jsonl").write_bytes(encoded)
        reference = (
            "owner-internal-research-policy" if args.internal_research
            else args.authorization_reference
        )
        scope = "internal_research" if args.internal_research else "authorized_collection"
        report.update(documents=len(records), paragraphs=sum(len(r["paragraphs"]) for r in records),
                      output_sha256=hashlib.sha256(encoded).hexdigest(),
                      authorization_reference=reference, use_scope=scope)
    report["elapsed_seconds"] = round(time.monotonic() - start, 3)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
