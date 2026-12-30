"""Compare base and CPU LoRA on a small validation-only synthetic-source proxy."""

import argparse
import hashlib
import json
import os
import random
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from csango_llm.data.processing.v1_research import model_text
from csango_llm.evaluation.metrics import _words, chrf_pp, normalize, ter
from csango_llm.inference.cpu_adapter import CpuAdapter
from csango_llm.monitoring import build_report


def metrics(hyp: list[str], refs: list[str]) -> dict[str, float]:
    overlap = sum(
        sum((Counter(_words(h)) & Counter(_words(r))).values())
        for h, r in zip(hyp, refs, strict=True)
    )
    total = sum(len(_words(s)) for s in hyp + refs)
    return {
        "chrF++": chrf_pp(hyp, refs),
        "TER": ter(hyp, refs),
        "exact_match": sum(normalize(h) == normalize(r) for h, r in zip(hyp, refs, strict=True))
        / len(refs),
        "lexical_f1": 2 * overlap / total if total else 0.0,
    }


def evaluate(
    base: Path, run: Path, frozen: Path, registry: Path, count: int, threads: int
) -> tuple[list[dict], int]:
    rights = json.loads(registry.read_text(encoding="utf-8-sig"))
    if rights.get("id") != "moma" or any(
        rights.get("rights", {}).get(k, {}).get("value") != "allowed"
        or not rights["rights"][k].get("evidence")
        for k in ("store", "evaluate")
    ):
        raise ValueError("local evaluation rights required")
    manifest_bytes = (frozen / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    data = (frozen / "validation/candidates.jsonl").read_bytes()
    expected = manifest["sha256"]["validation/candidates.jsonl"]
    if manifest["mode"] != "research" or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("validation checksum differs")
    if count < 1:
        raise ValueError("positive sample count required")
    candidates = [json.loads(line) for line in data.decode("utf-8-sig").splitlines() if line]
    if any(row["split"] != "validation" for row in candidates):
        raise ValueError("validation only")
    random.Random(42).shuffle(candidates)
    refs, groups, seen = [], set(), set()
    for row in candidates:
        try:
            target = model_text(row["cs_text"])
        except ValueError:
            continue
        if target.casefold() in seen:
            continue
        seen.add(target.casefold())
        groups.add(row["group_id"])
        refs.append(target)
        if len(refs) == count:
            break
    if not refs:
        raise ValueError("no validation examples")
    provider = CpuAdapter(base, run, threads)
    prompts = [
        provider.generate(
            t,
            "Translate Northern Csángó into standard Hungarian. Return only the translation.",
            base=True,
        )
        for t in refs
    ]
    if any(not p for p in prompts):
        raise ValueError("empty generated source")
    reports = []
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for name, is_base in (("base-proxy", True), ("lora-proxy", False)):
        start = time.monotonic()
        predictions = [
            provider.generate(
                p,
                "Translate standard Hungarian into Northern Csángó. Return only the translation.",
                base=is_base,
            )
            for p in prompts
        ]
        latency = (time.monotonic() - start) * 1000 / len(refs)
        scores = metrics(predictions, refs)
        config = json.dumps(
            {
                "model": provider.model_id,
                "version": provider.model_version,
                "mode": name,
                "source": "base-generated-hungarian",
                "seed": 42,
            },
            sort_keys=True,
        )
        benchmark = {
            "run_kind": "real",
            "split": "validation",
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "runs": {
                name: {
                    "summary": {
                        "split": "validation",
                        "run_id": name,
                        "model_config": config,
                        "dataset_version": "v1-validation-proxy",
                        "latency_ms": latency,
                        "metrics": [
                            {"metric": k, "score": v, "denominator": len(refs)}
                            for k, v in scores.items()
                        ],
                    },
                    "overall": {"count": len(refs), "failures": 0},
                }
            },
        }
        reports.append(
            build_report(
                benchmark,
                name,
                run_id=name + "-" + stamp.replace(":", "").replace("-", ""),
                run_kind="real",
                generated_at=stamp,
            )
        )
    return reports, len(groups)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "run", "frozen", "registry", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--count", type=int, default=8)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    if not args.output.resolve().is_relative_to(private) or args.output.exists():
        parser.error("output must be a new private file")
    reports, group_count = evaluate(
        args.base, args.run, args.frozen, args.registry, args.count, args.threads
    )
    args.output.write_text(
        json.dumps(
            {"evaluation": "synthetic_source_proxy", "validation_groups": group_count,
             "test_accessed": False, "reports": reports},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            [
                {k: r[k] for k in ("model_id", "sample_count", "metrics", "latency_ms")}
                for r in reports
            ]
        )
    )


if __name__ == "__main__":
    main()
