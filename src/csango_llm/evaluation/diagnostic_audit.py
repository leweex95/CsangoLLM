"""Audit private Kaggle diagnostics and H04 receipts without opening test data."""

import argparse
import json
import math
import time
from pathlib import Path

from csango_llm.evaluation.reproducibility import verify_exports
from csango_llm.selection.promotion import compare, digest
from csango_llm.selection.rescore_saved import file_sha, rescore
from csango_llm.training.research_data import load


def audit_diagnostics(snapshot: Path, operation: Path, notebook: Path | None = None) -> dict:
    start = time.perf_counter()
    train, rows, meta = load(snapshot / "manifest.json")
    names = ("qwen17", "qwen4")
    runs = {n: operation / "outputs/csango-paired-baselines" / n for n in names}
    scored = rescore(snapshot, operation / "dataset", runs)
    config = json.loads((operation / "selection-config.json").read_bytes())
    decision = json.loads((operation / "selection-decision.json").read_bytes())
    policy = {"minimum_gain": 1.0, "bootstrap": 1000, "seed": 42}
    protocol = config["protocol"]
    uploaded_train = [
        json.loads(line) for line in (operation / "dataset/train.jsonl").read_bytes().splitlines()
    ]
    checks = {
        "manifest_binding": config["manifest_sha256"] == decision["manifest_sha256"]
        == meta["manifest_sha256"],
        "protocol_binding": digest(protocol) == decision["protocol_sha256"],
        "policy_binding": digest(policy) == config["policy_sha256"] == decision["policy_sha256"],
        "validation_count": decision["count"] == len(rows),
        "group_count": decision["groups"] == len({r["group_id"] for r in rows}),
        "uploaded_train_order_matches": len(uploaded_train) == len(train) and all(
            all(a.get(k) == b[k] for k in ("hu", "cs_text"))
            for a, b in zip(uploaded_train, train, strict=True)
        ),
        "decoding_protocol": protocol == {
            "prompt": "{source}", "decoding": {"max_new_tokens": 128, "do_sample": False}
        },
    }
    if notebook is not None:
        cells = json.loads(notebook.read_bytes())["cells"]
        source = "\n".join("".join(c.get("source", [])) for c in cells if c["cell_type"] == "code")
        checks["notebook_prompt_and_decoding"] = all(fragment in source for fragment in (
            "Translate standard Hungarian into Northern Csángó.",
            "Return only the translation.", '"role": "user", "content": row["hu"]',
            "torch.manual_seed(42)", "max_new_tokens=128", "do_sample=False",
        ))
    if not checks["policy_binding"]:
        raise ValueError("recorded policy does not match reconstructed policy")
    envelopes = []
    baseline = None
    models = {}
    try:
        import sacrebleu  # pyright: ignore[reportMissingImports]
        metric = sacrebleu.CHRF(word_order=2)
        metric_version = sacrebleu.__version__
    except ImportError:
        metric = None
        metric_version = None
    for name in names:
        run = runs[name]
        saved = json.loads((run / "selection.json").read_bytes())
        report = json.loads((run / "report.json").read_bytes())
        training_path = operation / "selection-runs" / name / "training_report.json"
        training = json.loads(training_path.read_bytes())
        identity = training["identity"]
        adapter = training_path.parent / "adapter"
        cfg = json.loads((adapter / "adapter_config.json").read_bytes())
        identity_hash = file_sha(training_path)
        records = [
            p | {"id": row["id"]} for p, row in zip(saved["records"], rows, strict=True)
        ]
        envelope = {
            "model_identity": identity_hash, "protocol": protocol,
            "manifest_sha256": meta["manifest_sha256"], "records": records,
        }
        envelopes.append(envelope)
        if saved.get("baseline_records") is not None:
            baseline = envelope | {
                "model_identity": decision["champion"],
                "records": [p | {"id": row["id"]} for p, row in
                            zip(saved["baseline_records"], rows, strict=True)],
            }
        corpus = None
        if metric is not None:
            hypotheses = [p["output"] if not p["failed"] else "" for p in records]
            corpus = metric.corpus_score(hypotheses, [[r["cs_text"] for r in rows]]).score
        models[name] = {
            "model": report["model"], "revision": report["revision"],
            "report_sha256": file_sha(run / "report.json"),
            "training_report_sha256": identity_hash,
            "identity_matches": identity["config"] == {
                "model_id": report["model"], "revision": report["revision"]
            } and cfg.get("base_model_name_or_path") == report["model"],
            "adapter_hashes_match": training["export_sha256"] == saved["adapter_files"]
            and verify_exports(adapter, training["export_sha256"]),
            "source_report_hash_matches": training["source_report_sha256"]
            == saved["report_sha256"] == file_sha(run / "report.json"),
            "data_matches": identity["data"]["manifest_sha256"] == meta["manifest_sha256"]
            and identity["data"]["split_sha256"] == meta["split_sha256"]
            and report["train_count"] == meta["train_count"]
            and report["validation_count"] == len(rows),
            "prediction_denominator": len(records),
            "matched_base_available": saved.get("baseline_records") is not None,
            "mean_sentence_chrf": scored["models"][name]["mean_sentence_chrf"],
            "reported_corpus_chrf": report["validation_chrf_plusplus"],
            "recomputed_corpus_chrf": corpus,
            "corpus_score_matches": math.isclose(corpus, report["validation_chrf_plusplus"],
                                                 abs_tol=1e-8) if corpus is not None else None,
        }
    if baseline is None:
        raise ValueError("saved baseline predictions required")
    rebuilt = compare(snapshot, baseline, envelopes, policy)
    for key in ("count", "groups", "champion_score", "champion_failures", "decision", "selected"):
        checks["decision_" + key] = rebuilt[key] == decision[key]
    saved_candidates = {c["model_identity"]: c for c in decision["candidates"]}
    checks["candidate_metrics"] = len(saved_candidates) == len(rebuilt["candidates"]) and all(
        c == saved_candidates.get(c["model_identity"]) for c in rebuilt["candidates"]
    )
    return {
        "kind": "private_diagnostic_audit", "status": "PARTIAL",
        "checks": checks, "models": models, "sacrebleu_version": metric_version,
        "validation_count": len(rows), "validation_groups": rebuilt["groups"],
        "decision": rebuilt["decision"],
        "blockers": ["E10 formal evaluation unavailable", "one validation group",
                     "matched 4B base unavailable", "weak references",
                     "base weight hashes and complete runtime/code provenance unavailable"],
        "elapsed_seconds": time.perf_counter() - start,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "operation", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--notebook", type=Path, help="Local diagnostic notebook source")
    args = parser.parse_args()
    result = audit_diagnostics(args.snapshot, args.operation, args.notebook)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
