"""Bounded, validation-only comparison of pinned base models using injected engines."""

import math
import random
import re
import time
from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from csango_llm.data.processing.normalize import model_text
from csango_llm.evaluation.benchmark import digest, open_split
from csango_llm.evaluation.benchmark_runner import require_model_view
from csango_llm.evaluation.metrics import chrf_pp
from csango_llm.evaluation.runner import Model, ModelConfig, prompt_for


def compare_bases(directory, frozen: Mapping[str, Any], frozen_sha256: str,
                  specification: Mapping[str, Any], specification_sha256: str,
                  models: Mapping[str, Model]) -> dict[str, Any]:
    """Evaluate every frozen validation example. Never opens a test split.

    Engines are supplied by the caller and must implement the specified pinned
    checkpoint. No model download, service call, or accelerator allocation occurs
    in this orchestration layer.
    """
    if digest(specification) != specification_sha256:
        raise ValueError("candidate specification checksum differs")
    if set(specification) != {"schema_version", "models", "max_examples"}:
        raise ValueError("invalid candidate specification")
    candidates = specification["models"]
    limit = specification["max_examples"]
    if (specification["schema_version"] != 1 or type(limit) is not int
            or not 1 <= limit <= 1000 or not isinstance(candidates, list)
            or not 2 <= len(candidates) <= 3):
        raise ValueError("two or three pinned models and a bounded limit required")
    protocol = frozen["protocol"]
    bootstrap = protocol["bootstrap"]
    if type(bootstrap) is not int or not 0 <= bootstrap <= 1000:
        raise ValueError("bootstrap exceeds bounded comparison budget")
    configs = {}
    identities = set()
    for candidate in candidates:
        if not isinstance(candidate, dict) or set(candidate) != {"name", "model_id", "revision"}:
            raise ValueError("invalid candidate")
        name, model_id, revision = (candidate[k] for k in ("name", "model_id", "revision"))
        if (not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", name)
                or name in configs or not isinstance(model_id, str) or not model_id.strip()
                or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision)
                or (model_id, revision) in identities):
            raise ValueError("unique pinned model identities required")
        identities.add((model_id, revision))
        configs[name] = ModelConfig(
            model_id, revision, None, protocol["prompt"], protocol["decoding"], protocol["seed"]
        )
    if ("base" not in configs or set(configs) != set(models)
            or (configs["base"].base_model, configs["base"].revision)
            != (protocol["base_model"], protocol["base_revision"])):
        raise ValueError("base must match frozen protocol and engines must match candidates")
    rows = open_split(directory, frozen, frozen_sha256, "validation")
    if not rows or len(rows) > limit:
        raise ValueError("validation count exceeds the declared bound")
    require_model_view(rows)
    prompts = [prompt_for(protocol["prompt"], r["hu"]) for r in rows]
    if any(len(p) > 5000 or len(r["cs_text"]) > 5000
           for p, r in zip(prompts, rows, strict=True)):
        raise ValueError("validation example exceeds the bounded text limit")
    refs = [r["cs_text"] for r in rows]
    runs = {}
    sentence_scores = {}
    for name in sorted(configs):
        predictions = []
        latencies = []
        failures = 0
        for prompt in prompts:
            start = time.perf_counter()
            try:
                output = models[name](prompt, configs[name])
                if not isinstance(output, str) or len(output) > 5000:
                    raise ValueError("invalid model output")
                output = model_text(output)
            except Exception:
                output = ""
                failures += 1
            predictions.append(output)
            latencies.append((time.perf_counter() - start) * 1000)
        sentence_scores[name] = [
            chrf_pp([p], [r]) for p, r in zip(predictions, refs, strict=True)
        ]
        runs[name] = {
            "model_id": configs[name].base_model,
            "revision": configs[name].revision,
            "count": len(rows),
            "failures": failures,
            "corpus_chrf_pp": chrf_pp(predictions, refs),
            "mean_sentence_chrf_pp": sum(sentence_scores[name]) / len(rows),
            "mean_latency_ms": sum(latencies) / len(rows),
        }
    groups: dict[str, list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        groups[row["group_id"]].append(i)
    keys = sorted(groups)
    paired = {}
    for name in sorted(set(configs) - {"base"}):
        differences = [
            a - b for a, b in zip(sentence_scores[name], sentence_scores["base"], strict=True)
        ]
        totals = {key: sum(differences[i] for i in groups[key]) for key in keys}
        rng = random.Random(protocol["seed"])
        samples = []
        if len(keys) >= 2:
            for _ in range(bootstrap):
                draw = [rng.choice(keys) for _ in keys]
                samples.append(sum(totals[k] for k in draw) / sum(len(groups[k]) for k in draw))
        samples.sort()
        interval = (
            [samples[int((len(samples) - 1) * 0.025)],
             samples[int((len(samples) - 1) * 0.975)]]
            if samples else None
        )
        paired[name] = {
            "mean_sentence_chrf_pp_minus_base": sum(differences) / len(differences),
            "group_bootstrap_95": interval,
            "replicates": len(samples),
        }
    return {
        "kind": "development_base_comparison",
        "split": "validation",
        "test_accessed": False,
        "manifest_sha256": frozen_sha256,
        "specification_sha256": specification_sha256,
        "protocol_sha256": digest(protocol),
        "groups": len(keys),
        "runs": runs,
        "paired": paired,
        "limitations": [
            "Automatic metrics do not establish native authenticity.",
            "Intervals use grouped mean sentence chrF++ differences.",
            "Model identity and runtime depend on the caller's injected engines.",
        ],
    }
