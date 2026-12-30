"""Prepare and score a local, model-label-masked E01 human review worksheet.

Only the worksheet should be shown to the reviewer. Keep the key and raw outputs
local. Review both models against the same E01 rubric. No model or network is used.
"""

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from . import compare_cpu, hu_eval
else:
    import compare_cpu
    import hu_eval

NAMES = ("qwen", "mistral")
REASONS = {
    "correct",
    "grammar",
    "meaning",
    "omission",
    "addition",
    "instruction",
    "truncated",
    "uncertain",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_run(run):
    config = json.loads((run / "run-config.json").read_text(encoding="utf-8"))
    expected = {
        "model_sha256": compare_cpu.MODELS,
        "runtime_sha256": compare_cpu.RUNTIME_SHA,
        "cases_sha256": compare_cpu.CASES_SHA,
        "settings": compare_cpu.SETTINGS,
    }
    if config != expected:
        raise ValueError("run configuration mismatch")
    results = {}
    for name in NAMES:
        _, _, complete = compare_cpu.read_checkpoint(name, run)
        if not complete:
            raise ValueError("completed model checkpoint required")
        path = run / f"{name}.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if len(rows) != len(hu_eval.CASES):
            raise ValueError("incomplete run")
        for i, (row, (category, prompt, patterns)) in enumerate(
            zip(rows, hu_eval.CASES, strict=True), 1
        ):
            if (
                row["case"] != i
                or row["category"] != category
                or not isinstance(row["output"], str)
                or row["passed"] != hu_eval.score_case(row["output"], patterns, category, prompt)
            ):
                raise ValueError("invalid or misaligned run")
        results[name] = rows
    return results


def build_sheet(run):
    results = load_run(run)
    rng = random.Random(42)
    cases, mapping = [], []
    for i, (category, prompt, _) in enumerate(hu_eval.CASES):
        order = list(NAMES)
        rng.shuffle(order)
        mapping.append(dict(zip(("A", "B"), order, strict=True)))
        slots = {
            slot: {"output": results[name][i]["output"], "decision": None, "reason": None}
            for slot, name in mapping[-1].items()
        }
        cases.append({"case": i + 1, "category": category, "prompt": prompt, "slots": slots})
    key = {
        "version": 1,
        "run_sha256": {n: sha(run / f"{n}.jsonl") for n in NAMES},
        "mapping": mapping,
    }
    return {"version": 1, "cases": cases}, key


def prepare(run, directory):
    sheet, key = build_sheet(run)
    directory.mkdir(parents=True, exist_ok=False)
    for name, value in (("worksheet.json", sheet), ("key.json", key)):
        with (directory / name).open("x", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")


def score(run, directory):
    expected, key = build_sheet(run)
    stored_key = json.loads((directory / "key.json").read_text(encoding="utf-8"))
    sheet = json.loads((directory / "worksheet.json").read_text(encoding="utf-8"))
    if (
        stored_key != key
        or sheet.get("version") != 1
        or len(sheet["cases"]) != len(expected["cases"])
    ):
        raise ValueError("review key or worksheet mismatch")
    counts = {name: defaultdict(Counter) for name in NAMES}
    paired = Counter()
    for case, original, mapping in zip(
        sheet["cases"], expected["cases"], key["mapping"], strict=True
    ):
        if any(case[k] != original[k] for k in ("case", "category", "prompt")):
            raise ValueError("worksheet content changed")
        if set(case["slots"]) != {"A", "B"}:
            raise ValueError("invalid review slots")
        decisions = {}
        for slot, name in mapping.items():
            entry = case["slots"][slot]
            if entry["output"] != original["slots"][slot]["output"]:
                raise ValueError("review output changed")
            decision, reason = entry["decision"], entry["reason"]
            if decision not in ("pass", "fail", "uncertain") or reason not in REASONS:
                raise ValueError("all decisions and reasons are required")
            if (decision == "pass") != (reason == "correct") or (
                (decision == "uncertain") != (reason == "uncertain")
            ):
                raise ValueError("inconsistent review decision and reason")
            counts[name][case["category"]][decision] += 1
            decisions[name] = decision == "pass"
        paired[
            "both_pass"
            if all(decisions.values())
            else "neither_pass"
            if not any(decisions.values())
            else "qwen_only"
            if decisions["qwen"]
            else "mistral_only"
        ] += 1
    return {
        "scope": "E01 self-authored development cases",
        "reviewed_by_category": counts,
        "paired": dict(paired),
        "selection": "manual decision required",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--score", action="store_true")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    args = parser.parse_args()
    artifacts = Path(__file__).resolve().parents[2] / "artifacts"
    if not all(p.resolve().is_relative_to(artifacts) for p in (args.run, args.review)):
        parser.error("run and review must be within artifacts")
    if args.prepare:
        prepare(args.run, args.review)
    else:
        print(json.dumps(score(args.run, args.review), indent=2))


if __name__ == "__main__":
    main()
