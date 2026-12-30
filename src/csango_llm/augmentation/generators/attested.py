"""Deterministic, reviewed-slot substitution over train-only retrieved evidence."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from csango_llm.augmentation.framework import Config, Context, Draft, generate
from csango_llm.augmentation.templates import digest

Row = Mapping[str, Any]
SLOT_MATCH = ("pos", "sense", "inflection", "number", "domain", "restriction")
VERSION = "d03-attested-v1"


@dataclass(frozen=True)
class Choice:
    draft: Draft
    template_id: str
    lexicon_id: str
    review_ref: str
    example_ids: tuple[str, ...]


def _token(template: str, original: str) -> str | None:
    if template.count("{slot}") != 1:
        return None
    before, after = template.split("{slot}")
    if ((before and re.match(r"\w", before[-1])) or (after and re.match(r"\w", after[0]))
            or not original.startswith(before) or not original.endswith(after)):
        return None
    end = len(original) - len(after) if after else len(original)
    token = original[len(before):end]
    return token if token.isalpha() else None


def _contains(text: str, form: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(form.casefold()) + r"(?!\w)", text.casefold()))


class AttestedSubstitution:
    """Use D02 templates and separately reviewed B06 form-feature annotations.

    B06 stores paired forms without grammatical features. The annotations bind
    those features to an exact lexicon entry hash and form. Missing features
    cause abstention; no inflections are synthesized.
    """

    def __init__(self, templates: Sequence[Row], annotations: Mapping[str, Sequence[Row]]):
        self.by_parent: dict[str, list[Row]] = {}
        self.annotations = annotations
        seen = set()
        for template in templates:
            ident = template.get("id")
            body = {k: v for k, v in template.items() if k != "id"}
            parents = template.get("parent_ids")
            if (not isinstance(ident, str) or ident != "tpl-" + digest(body) or ident in seen
                    or template.get("split") != "train"
                    or template.get("provenance_type") != "derived_template"
                    or not isinstance(parents, list) or len(parents) != 1
                    or not isinstance(parents[0], str)):
                raise ValueError("invalid or duplicate train template")
            seen.add(ident)
            self.by_parent.setdefault(parents[0], []).append(template)

    def choose(self, ctx: Context) -> Choice | None:
        """Choose only exact attested forms with reviewed compatible features.

        Call through D01 generate to enforce rights, ancestry and train retrieval.
        """
        parent = ctx.parent
        if parent.get("split") != "train" or parent.get("target_origin") != "attested":
            raise ValueError("train attested parent required")
        options = []
        for template in self.by_parent.get(parent["id"], ()):
            if (template.get("source_id") != parent.get("source_id")
                    or template.get("rights_ref") != parent.get("rights_ref")):
                continue
            slot = template.get("slot", {})
            old_hu = _token(template.get("hu", ""), parent["hu"])
            old_cs = _token(template.get("cs_text", ""), parent["cs_text"])
            if not old_hu or not old_cs or any(not slot.get(k) for k in SLOT_MATCH):
                continue
            for entry in ctx.lexicon:
                if (entry.get("provenance_type") != "attested"
                        or entry.get("quality_status") != "accepted"):
                    continue
                for annotation in self.annotations.get(entry["id"], ()):
                    if (annotation.get("status") != "accepted"
                            or annotation.get("lexicon_sha256") != digest(dict(entry))
                            or not isinstance(annotation.get("review_ref"), str)
                            or not annotation["review_ref"].strip()
                            or any(annotation.get(k) != slot[k] for k in SLOT_MATCH)):
                        continue
                    hu_form, cs_form = annotation.get("hu"), annotation.get("cs")
                    if (not isinstance(hu_form, str) or not isinstance(cs_form, str)
                            or not hu_form.isalpha() or not cs_form.isalpha()):
                        continue
                    form = {"hu": hu_form, "cs": cs_form}
                    if (form not in entry.get("forms", ())
                            or (hu_form.casefold(), cs_form.casefold())
                            == (old_hu.casefold(), old_cs.casefold())):
                        continue
                    hu = template["hu"].replace("{slot}", form["hu"])
                    cs = template["cs_text"].replace("{slot}", form["cs"])
                    # Retrieved train examples break ties between equally reviewed forms.
                    evidence = tuple(sorted(r["id"] for r in ctx.examples
                                            if _contains(r["hu"], form["hu"])
                                            and _contains(r["cs_text"], form["cs"])))
                    tie = digest([ctx.seed, ctx.attempt, template["id"], entry["id"], form])
                    choice = Choice(Draft(hu, cs), template["id"], entry["id"],
                                    annotation["review_ref"], evidence)
                    options.append((-len(evidence), tie, choice))
        return min(options, key=lambda x: (x[0], x[1]))[2] if options else None


def run_pilot(
    *, templates: Sequence[Row], annotations: Mapping[str, Sequence[Row]],
    parents: Sequence[Row], lexicon: Sequence[Row], concepts: Mapping[str, Row],
    assignments: Sequence[Row], ancestry: Mapping[str, Sequence[str]],
    registry: Mapping[str, Row], work: Path, config: Config | None = None,
    max_per_parent: int = 5, domains: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Run a new bounded D01 pilot and record exact substitution evidence.

    The ablation removes retrieved examples while retaining the same dictionary
    and template. It measures structural output differences, not linguistic quality.
    """
    if max_per_parent < 1:
        raise ValueError("positive parent cap required")
    generator = AttestedSubstitution(templates, annotations)
    amap = {a["id"]: a for a in assignments}
    parent_ids = {p["id"] for p in parents}
    for template in templates:
        pid = template["parent_ids"][0]
        assignment = amap.get(pid)
        if (pid not in parent_ids or not assignment or assignment["split"] != "train"
                or template.get("group_id") != assignment["group_id"]):
            raise PermissionError("template parent is not in the frozen training set")
    cfg = config or Config()
    version = VERSION + "-" + digest([templates, annotations, max_per_parent])
    choices: dict[int, Choice] = {}
    parent_counts: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    ablation: Counter[str] = Counter()

    def local(ctx: Context) -> Draft | None:
        choice = generator.choose(ctx)
        baseline = generator.choose(replace(ctx, examples=()))
        no_retrieval = generator.choose(replace(ctx, examples=(), lexicon=()))
        ablation["contexts"] += 1
        ablation["with_examples"] += int(choice is not None)
        ablation["without_examples"] += int(baseline is not None)
        ablation["without_retrieval"] += int(no_retrieval is not None)
        ablation["different_draft"] += int(
            (choice.draft if choice else None) != (baseline.draft if baseline else None)
        )
        if choice is None or parent_counts[ctx.parent["id"]] >= max_per_parent:
            return None
        key = (choice.draft.hu.casefold(), choice.draft.cs_text.casefold())
        if key in seen:
            return None
        seen.add(key)
        parent_counts[ctx.parent["id"]] += 1
        choices[ctx.attempt] = choice
        return choice.draft

    manifest = generate(parents=parents, lexicon=lexicon, concepts=concepts,
                        assignments=assignments, ancestry=ancestry, registry=registry,
                        generator=local, generator_version=version, method="attested_substitution",
                        work=work, config=cfg, domains=domains)
    rows = [json.loads(line) for line in (work / "candidates.jsonl").read_text(
        encoding="utf-8").splitlines()]
    by_id = {digest([manifest["fingerprint"], attempt]): choice
             for attempt, choice in choices.items()}
    evidence = []
    for row in rows:
        choice = by_id[row["id"]]
        evidence.append({"candidate_id": row["id"], "template_id": choice.template_id,
                         "lexicon_id": choice.lexicon_id, "review_ref": choice.review_ref,
                         "retrieved_example_ids": list(choice.example_ids)})
    data = b"".join(json.dumps(r, ensure_ascii=False, sort_keys=True).encode() + b"\n"
                    for r in evidence)
    (work / "d03_evidence.jsonl").write_bytes(data)
    candidates = (work / "candidates.jsonl").read_bytes()
    (work / "synthetic_attested_candidates.jsonl").write_bytes(candidates)
    receipt = {"version": version, "framework_fingerprint": manifest["fingerprint"],
               "candidate_sha256": hashlib.sha256(candidates).hexdigest(),
               "evidence_sha256": hashlib.sha256(data).hexdigest(),
               "count": len(rows), "by_parent": dict(parent_counts),
               "ablation": dict(ablation), "sample_review_ids": [r["id"] for r in rows[:20]],
               "status": "unreviewed", "quality_gain_established": False}
    (work / "d03_pilot.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8")
    return receipt
