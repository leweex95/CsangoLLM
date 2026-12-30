"""Dev-only Mistral comparison on the existing self-authored E01 prompts."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

if __package__:
    from . import hu_eval
else:
    import hu_eval

MODEL = "mistralai/Mistral-7B-Instruct-v0.3"
REVISION = "d537764226fbe39c85328238895914e5b6a98116"
BASELINE = "Qwen/Qwen3-4B-Instruct-2507"
CASES_SHA256 = "f8c5383e43cb2c1dc3a6bdece3e09ea05f339b55831918360c48a81f746764fd"


def verify_cases() -> None:
    payload = json.dumps(hu_eval.CASES, ensure_ascii=False, separators=(",", ":")).encode()
    if hashlib.sha256(payload).hexdigest() != CASES_SHA256:
        raise ValueError("E01 development prompts or scoring rules changed")


def reviewed_counts(ids: list[int]) -> dict[str, int]:
    """Count explicitly reviewed passing cases, rejecting invalid identifiers."""
    if any(type(i) is not int or not 1 <= i <= len(hu_eval.CASES) for i in ids):
        raise ValueError("invalid reviewed case ID")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate reviewed case ID")
    return dict(Counter(hu_eval.CASES[i - 1][0] for i in ids))


def summarize(result: dict, baseline_review: dict, candidate_ids: list[int] | None = None) -> dict:
    """Validate case alignment and report aggregates without exposing generated text."""
    verify_cases()
    if (result["model_id"], result["revision"]) != (MODEL, REVISION):
        raise ValueError("candidate checkpoint mismatch")
    rows = result["cases"]
    if len(rows) != len(hu_eval.CASES):
        raise ValueError("incomplete candidate run")
    automatic: Counter[str] = Counter()
    for i, (row, (category, prompt, patterns)) in enumerate(
        zip(rows, hu_eval.CASES, strict=True), 1
    ):
        if row["case"] != i or row["category"] != category:
            raise ValueError("candidate case alignment mismatch")
        passed = hu_eval.score_case(row["output"], patterns, category, prompt)
        if row["passed"] != passed:
            raise ValueError("candidate automatic score mismatch")
        if passed:
            automatic[category] += 1
    baseline = baseline_review["passing_case_ids"][BASELINE]
    return {
        "scope": "self-authored Hungarian development prompts only",
        "candidate": MODEL,
        "revision": REVISION,
        "cases_sha256": CASES_SHA256,
        "cases": len(rows),
        "candidate_automatic_by_category": dict(automatic),
        "baseline_reviewed_by_category": reviewed_counts(baseline),
        "candidate_reviewed_by_category": (
            reviewed_counts(candidate_ids) if candidate_ids is not None else None
        ),
        "selection": "provisional; compare reviewed results only",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run-on-free-cuda", action="store_true")
    mode.add_argument("--summarize", type=Path, help="Existing local candidate result")
    parser.add_argument("--output", type=Path, help="New ignored local result file")
    parser.add_argument("--reviewed-passing-ids", type=Path, help="Local JSON list of reviewed IDs")
    args = parser.parse_args()
    verify_cases()
    baseline = json.loads(Path(__file__).with_name("hu-review.json").read_text(encoding="utf-8"))
    if args.summarize:
        result = json.loads(args.summarize.read_text(encoding="utf-8"))
        ids = (
            json.loads(args.reviewed_passing_ids.read_text(encoding="utf-8"))
            if args.reviewed_passing_ids else None
        )
        print(json.dumps(summarize(result, baseline, ids), ensure_ascii=False, indent=2))
        return
    if args.output is None or args.reviewed_passing_ids:
        parser.error("a new --output is required for a run; review after generation")
    artifacts = Path(__file__).resolve().parents[2] / "artifacts"
    if not args.output.resolve().is_relative_to(artifacts):
        raise ValueError("output must remain in the ignored artifacts directory")
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("free CUDA GPU required")
    if args.output.exists():
        raise FileExistsError(args.output)
    # Reuse E01's sampling, quantization, warm-up, scoring and native chat templates.
    result = hu_eval.run_model(MODEL, REVISION)
    summary = summarize(result, baseline)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
