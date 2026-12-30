import json

import pytest

from csango_llm.data.processing.batch import digest, select_batch
from csango_llm.data.processing.pairs import VILLAGES


def fixture():
    rows = [{"id": f"id-{i}", "record_id": f"record-{i}", "group_id": f"group-{i}",
             "cs_raw": "MOCK", "cs_text": "MOCK", "lineage": [f"parent-{i}"],
             "split": "train", "settlement": VILLAGES[i % 3]} for i in range(15)]
    prior = (json.dumps({"candidate_id": rows[0]["id"], **rows[0]}) + "\n").encode()
    quarantine = json.dumps({"assignment_sha256": "assignment", "excluded_ids": [
        "parent-1",
    ]}).encode()
    return rows, prior, quarantine


def test_disjoint_selection_and_quarantine():
    rows, prior, quarantine = fixture()
    selected, evidence = select_batch(
        rows, prior, quarantine, prior_sha256=digest(prior),
        quarantine_sha256=digest(quarantine), assignment_sha256="assignment", size=6,
    )
    reversed_selection, _ = select_batch(
        list(reversed(rows)), prior, quarantine, prior_sha256=digest(prior),
        quarantine_sha256=digest(quarantine), assignment_sha256="assignment", size=6,
    )
    assert selected == reversed_selection
    assert not {"id-0", "id-1"}.intersection(selected)
    assert len(set(selected)) == 6
    assert evidence["eligible_count"] == 13


def test_rejects_bad_evidence_and_nontrain():
    rows, prior, quarantine = fixture()
    def select(prior_hash: str, assignment_hash: str):
        return select_batch(
            rows, prior, quarantine, prior_sha256=prior_hash,
            quarantine_sha256=digest(quarantine), assignment_sha256=assignment_hash, size=6,
        )

    with pytest.raises(ValueError):
        select("wrong", "assignment")
    with pytest.raises(ValueError):
        select(digest(prior), "wrong")
    rows[2]["split"] = "test"
    with pytest.raises(ValueError):
        select(digest(prior), "assignment")
