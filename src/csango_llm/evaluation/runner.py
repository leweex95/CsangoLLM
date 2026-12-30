"""Local, provider-independent validation runner. Final test access belongs to E10."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

from csango_llm.data.processing.normalize import model_text

from .metrics import _words, assessment, chrf_pp, normalize, ter


@dataclass(frozen=True)
class ModelConfig:
    base_model: str
    revision: str
    adapter: str | None
    prompt: str
    decoding: dict[str, Any]
    seed: int


class Model(Protocol):
    def __call__(self, prompt: str, config: ModelConfig, /) -> str: ...


Reviewer = Callable[[str, str, str], tuple[int | None, list[str]]]


def prompt_for(template: str, source: str) -> str:
    from string import Formatter

    fields = [field for _, field, _, _ in Formatter().parse(template) if field is not None]
    if fields != ["source"] or "{source}" not in template:
        raise ValueError("prompt requires one plain source field")
    return template.format(source=model_text(source))


def scores(hyp: list[str], refs: list[str]) -> dict[str, float]:
    if not refs or len(hyp) != len(refs):
        raise ValueError("nonempty paired predictions required")
    exact = sum(normalize(h) == normalize(r) for h, r in zip(hyp, refs, strict=True))
    overlap = sum(
        sum((Counter(_words(h)) & Counter(_words(r))).values())
        for h, r in zip(hyp, refs, strict=True)
    )
    nh = sum(len(_words(h)) for h in hyp)
    nr = sum(len(_words(r)) for r in refs)
    return {
        "chrF++": chrf_pp(hyp, refs),
        "TER": ter(hyp, refs),
        "exact_match": exact / len(refs),
        "lexical_f1": 2 * overlap / (nh + nr) if nh + nr else 0.0,
    }


def load_validation(directory: Path, manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Read only the declared validation file after checking its exact byte hash."""
    entry = manifest["validation"]
    name = entry["file"]
    if Path(name).name != name or name in (".", ".."):
        raise ValueError("validation file must be a basename")
    data = (directory / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("validation checksum mismatch")
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    ids = set()
    for row in rows:
        if row.get("split") != "validation" or not all(
            isinstance(row.get(k), str) and row[k].strip()
            for k in ("id", "hu", "cs_text", "group_id")
        ):
            raise ValueError("invalid validation record")
        if row["id"] in ids:
            raise ValueError("duplicate example ID")
        # Reject unresolved editorial markup before any model or reviewer sees
        # the record. The original bytes and any raw evidence remain untouched.
        row["hu"] = model_text(row["hu"])
        row["cs_text"] = model_text(row["cs_text"])
        ids.add(row["id"])
    if not rows or len(rows) != entry["count"]:
        raise ValueError("validation count mismatch")
    return rows


def evaluate(
    directory: Path,
    manifest: Mapping[str, Any],
    config: ModelConfig,
    model: Model,
    *,
    reviewer: Reviewer | None = None,
) -> dict[str, Any]:
    rows = load_validation(directory, manifest)
    records = []
    hypotheses = []
    strata: dict[str, list[int]] = defaultdict(list)
    domains: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        prompt = prompt_for(config.prompt, row["hu"])
        start = time.perf_counter()
        error = None
        try:
            output = model(prompt, config)
            if not isinstance(output, str):
                raise TypeError("model output must be text")
            if not normalize(output):
                error = "refusal"
            else:
                output = model_text(output)
        except TimeoutError:
            output, error = "", "timeout"
        except Exception:
            output, error = "", "model_error"
        latency = (time.perf_counter() - start) * 1000
        rubric = assessment(0, [error]) if error else assessment(None, [])
        if not error and reviewer:
            rubric = assessment(*reviewer(row["hu"], row["cs_text"], output))
        strata[row.get("settlement") or "unknown"].append(len(records))
        domains[row.get("domain") or "unknown"].append(len(records))
        records.append(
            {
                "id": row["id"],
                "group_id": row["group_id"],
                "prediction": output,
                "latency_ms": latency,
                "failure": error,
                "assessment": rubric,
            }
        )
        hypotheses.append(output)
    refs = [row["cs_text"] for row in rows]
    overall = scores(hypotheses, refs)
    summary = {
        "schema_version": "1.0.0",
        "run_id": "validation",
        "dataset_version": manifest["dataset_version"],
        "split": "validation",
        "model_config": json.dumps(asdict(config), sort_keys=True),
        "metrics": [
            {"metric": k, "score": v, "denominator": len(rows)} for k, v in overall.items()
        ],
        "latency_ms": sum(r["latency_ms"] for r in records) / len(rows),
        "limitations": ["Automatic metrics do not establish native authenticity."],
    }
    return {
        "summary": summary,
        "split_sha256": manifest["validation"]["sha256"],
        "records": records,
        "failures": sum(r["failure"] is not None for r in records),
        "settlements": {
            key: {
                "count": len(ix),
                "scores": scores([hypotheses[i] for i in ix], [refs[i] for i in ix]),
            }
            for key, ix in strata.items()
        },
        "domains": {
            key: {
                "count": len(ix),
                "scores": scores([hypotheses[i] for i in ix], [refs[i] for i in ix]),
            }
            for key, ix in domains.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run validation with a local fixture provider")
    parser.add_argument("directory", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    config = ModelConfig("fixture", "fixture", None, "{source}", {}, 42)
    result = evaluate(args.directory, manifest, config, lambda prompt, _: fixture[prompt])
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result | {"run_kind": "fixture"}, out, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
