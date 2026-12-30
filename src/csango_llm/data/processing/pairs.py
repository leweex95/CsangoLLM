"""Private B05 Hungarian drafts from frozen Northern Csángó training candidates."""

import argparse
import hashlib
import json
import os
import random
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .normalize import model_text

VERSION = "b05-4"
VILLAGES = ("Jugán", "Kelgyest", "Szabófalva")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def training_rows(directory: Path, expected: str) -> list[dict]:
    manifest = directory / "manifest.json"
    if file_sha(manifest) != expected:
        raise ValueError("B04 manifest checksum differs")
    data = json.loads(manifest.read_bytes())
    path = directory / "train/candidates.jsonl"
    if data["mode"] != "research" or file_sha(path) != data["sha256"]["train/candidates.jsonl"]:
        raise ValueError("B04 training checksum or mode differs")
    rows = [json.loads(line) for line in path.read_bytes().splitlines() if line]
    if any(r["split"] != "train" or r["settlement"] not in VILLAGES for r in rows):
        raise ValueError("unexpected split or village")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate candidate ID")
    return rows


def sample(rows: list[dict], size: int = 50, seed: int = 42) -> list[dict]:
    """Allocate proportionally using largest remainders and stable seeded draws."""
    if not 0 < size <= len(rows):
        raise ValueError("invalid sample size")
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["settlement"]].append(row)
    if set(groups) != set(VILLAGES) or size < len(groups):
        raise ValueError("all core villages required")
    quota = {v: size * len(groups[v]) / len(rows) for v in VILLAGES}
    counts = {v: max(1, int(quota[v])) for v in VILLAGES}
    while sum(counts.values()) < size:
        v = max(VILLAGES, key=lambda x: (quota[x] - counts[x], x))
        counts[v] += 1
    while sum(counts.values()) > size:
        v = max((x for x in VILLAGES if counts[x] > 1), key=lambda x: counts[x] - quota[x])
        counts[v] -= 1
    result = []
    for v in VILLAGES:
        ordered = sorted(groups[v], key=lambda r: r["id"])
        result.extend(random.Random(seed).sample(ordered, counts[v]))
    return result


def request(port: int, endpoint: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{port}{endpoint}", data=body,
                                 headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=300) as response:
        return json.load(response)


def start_server(exe: Path, model: Path, port: int) -> subprocess.Popen:
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    return subprocess.Popen(
        [str(exe.resolve()), "-m", str(model.resolve()), "--offline", "--host", "127.0.0.1",
         "--port", str(port), "--ctx-size", "8192", "--parallel", "4", "--threads", "6",
         "--n-gpu-layers", "0"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, creationflags=flags,
    )


def complete(port: int, prompt: str) -> dict:
    response = request(port, "/v1/chat/completions", {
        "messages": [{"role": "user", "content": prompt}], "temperature": 0,
        "seed": 42, "max_tokens": 144, "response_format": {"type": "json_object"},
    })
    return json.loads(response["choices"][0]["message"]["content"])


def assess(row: dict, port: int, *, moma_editorial_brackets: bool = False) -> dict:
    """Translate the dialect into Hungarian, then obtain a separate model review."""
    try:
        readable = model_text(
            row["cs_text"],
            editorial_brackets=moma_editorial_brackets and row.get("source_id") == "moma",
        )
    except ValueError as exc:
        return {"status": "rejected", "reason": str(exc)}
    source = json.dumps({"readable": readable, "village": row["settlement"]}, ensure_ascii=False)
    draft = complete(port, "Translate this Northern Csángó utterance into standard Hungarian. "
                     "Preserve meaning, names, negation, tense and uncertainty. Do not invent "
                     "missing content. Return JSON with keys hu (string), ambiguous (boolean), "
                     "notes (five words). Use an empty hu if meaning is unclear. Input: " + source)
    hu = draft.get("hu")
    if not isinstance(hu, str) or not hu.strip() or draft.get("ambiguous") is not False:
        return {"status": "rejected", "reason": "ambiguous_translation", "draft": draft}
    try:
        hu = model_text(hu)
    except ValueError as exc:
        return {"status": "rejected", "reason": str(exc), "draft": draft}
    draft["hu"] = hu
    review = complete(port, "Review the translation from Northern Csángó to standard Hungarian. "
                      "Check meaning, completeness, dialect interpretation and ambiguity. "
                      "Reject uncertain readings. Return JSON with fidelity, completeness and "
                      "dialect (each 'pass' or 'uncertain' or 'fail'), and notes (five words). "
                      "Source: " + source + " Hungarian: " + json.dumps(hu, ensure_ascii=False))
    passed = all(review.get(k) == "pass" for k in ("fidelity", "completeness", "dialect"))
    return {"status": "machine_reviewed" if passed else "rejected",
            "reason": None if passed else "review_uncertain", "draft": draft, "review": review}


def summarize(output: Path, rows: list[dict]) -> dict:
    """Check draft provenance against the selected training records and count reviews."""
    entries = [json.loads(line) for line in (output / "drafts.jsonl").read_bytes().splitlines()]
    by_id = {r["id"]: r for r in rows}
    if len(entries) != len(by_id) or len({e["candidate_id"] for e in entries}) != len(by_id):
        raise ValueError("incomplete or duplicate pilot records")
    criteria: Counter = Counter()
    reasons: Counter = Counter()
    for entry in entries:
        row = by_id.get(entry["candidate_id"])
        if not row or any(entry[k] != row[k] for k in
                          ("cs_raw", "cs_text", "record_id", "group_id", "lineage")):
            raise ValueError("draft provenance differs from source")
        if entry["split"] != "train" or entry["linguistically_reviewed"]:
            raise ValueError("unexpected split or review claim")
        for key in ("fidelity", "completeness", "dialect"):
            criteria[f"{key}:{entry.get('review', {}).get(key, 'not_reviewed')}"] += 1
        if entry.get("reason"):
            reasons[entry["reason"]] += 1
    return {"version": VERSION, "sample_size": len(rows),
            "by_village": {v: dict(Counter(e["status"] for e in entries if e["settlement"] == v))
                           for v in VILLAGES},
            "rejection_reasons": dict(reasons), "model_review_criteria": dict(criteria),
            "provenance_matches": len(entries), "linguistically_reviewed": 0,
            "independently_validated": 0, "drafts_sha256": file_sha(output / "drafts.jsonl"),
            "config_sha256": file_sha(output / "config.json")}


def pilot(directory: Path, expected: str, exe: Path, model: Path, output: Path,
          authorization: str, *, moma_editorial_brackets: bool = False,
          selection: tuple[list[str], dict] | None = None) -> dict:
    """Run the fixed training-only pilot. Checkpoint each result in private storage."""
    available = training_rows(directory, expected)
    if selection is None:
        rows = sample(available)
    else:
        ids, _ = selection
        by_id = {row["id"]: row for row in available}
        if not ids or len(ids) != len(set(ids)) or not set(ids) <= by_id.keys():
            raise ValueError("invalid selected training IDs")
        rows = [by_id[ident] for ident in ids]
    config: dict = {"version": VERSION, "seed": 42, "slots": 4, "threads": 6,
              "source_manifest_sha256": expected,
              "model_sha256": file_sha(model), "runtime_sha256": file_sha(exe),
              "authorization_reference": authorization, "sample_size": len(rows),
              "moma_editorial_brackets": moma_editorial_brackets}
    if selection is not None:
        config["selection"] = selection[1]
    output.mkdir(parents=True, exist_ok=True)
    config_path = output / "config.json"
    if config_path.exists():
        if json.loads(config_path.read_bytes()) != config:
            raise ValueError("pilot checkpoint configuration differs")
    else:
        config_path.write_bytes((json.dumps(config, indent=2) + "\n").encode())
    checkpoint = output / "drafts.jsonl"
    done = {}
    if checkpoint.exists():
        for line in checkpoint.read_bytes().splitlines():
            entry = json.loads(line)
            if entry["candidate_id"] in done:
                raise ValueError("duplicate checkpoint ID")
            done[entry["candidate_id"]] = entry
    if set(done) - {r["id"] for r in rows}:
        raise ValueError("checkpoint contains IDs outside the pilot")
    started = time.monotonic()
    if len(done) < len(rows):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        server = start_server(exe, model, port)
        try:
            deadline = time.monotonic() + 180
            while True:
                if server.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("local model did not start")
                try:
                    request(port, "/health")
                    break
                except (OSError, ValueError):
                    time.sleep(1)
            def evaluate(row: dict) -> dict:
                try:
                    return assess(row, port, moma_editorial_brackets=moma_editorial_brackets)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    return {"status": "rejected", "reason": "model_response_error",
                            "error_type": type(exc).__name__}

            pending = [row for row in rows if row["id"] not in done]
            with checkpoint.open("ab") as stream, ThreadPoolExecutor(max_workers=4) as pool:
                for row, assessment in zip(pending, pool.map(evaluate, pending), strict=True):
                    entry = {"candidate_id": row["id"], "record_id": row["record_id"],
                             "group_id": row["group_id"], "split": "train",
                             "settlement": row["settlement"], "source_id": row["source_id"],
                             "source_locator": row["source_locator"],
                             "rights_ref": row["rights_ref"],
                             "lineage": row["lineage"], "cs_raw": row["cs_raw"],
                             "cs_text": row["cs_text"], "target_origin": row["provenance_type"],
                             "source_origin": "synthetic", "method": VERSION,
                             "linguistically_reviewed": False, "independently_validated": False,
                             **assessment}
                    stream.write((json.dumps(entry, ensure_ascii=False) + "\n").encode())
                    stream.flush()
                    os.fsync(stream.fileno())
                    done[row["id"]] = entry
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
    villages = {}
    reasons: Counter = Counter()
    for v in VILLAGES:
        entries = [e for e in done.values() if e["settlement"] == v]
        villages[v] = dict(Counter(e["status"] for e in entries))
        reasons.update(e["reason"] for e in entries if e.get("reason"))
    report = {"version": VERSION, "sample_size": len(rows), "by_village": villages,
              "rejection_reasons": dict(reasons), "linguistically_reviewed": 0,
              "independently_validated": 0,
              "elapsed_seconds_this_run": round(time.monotonic() - started, 3),
              "drafts_sha256": file_sha(checkpoint), "config_sha256": file_sha(config_path)}
    (output / "report.json").write_bytes((json.dumps(report, indent=2, ensure_ascii=False)
                                          + "\n").encode())
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b04", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--server", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--authorization", required=True)
    parser.add_argument("--moma-editorial-brackets", action="store_true",
                        help="opt in to verified MoMa editorial bracket handling")
    parser.add_argument("--summarize", action="store_true", help="audit existing pilot output")
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
    if not args.output.resolve().is_relative_to(private):
        parser.error("output must be in private research storage")
    if args.summarize:
        report = summarize(args.output, sample(training_rows(args.b04, args.manifest_sha256)))
        (args.output / "audit.json").write_bytes((json.dumps(report, indent=2, ensure_ascii=False)
                                                 + "\n").encode())
    else:
        report = pilot(args.b04, args.manifest_sha256, args.server, args.model, args.output,
                       args.authorization, moma_editorial_brackets=args.moma_editorial_brackets)
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
