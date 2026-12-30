import hashlib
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
    options = dict(prior_sha256=hashlib.sha256(prior).hexdigest(),
                   quarantine_sha256=digest(quarantine), assignment_sha256="assignment", size=6)
    selected, evidence = select_batch(rows, prior, quarantine, **options)
    assert selected == select_batch(list(reversed(rows)), prior, quarantine, **options)[0]
    assert not {"id-0", "id-1"}.intersection(selected)
    assert len(set(selected)) == 6
    assert evidence["eligible_count"] == 13


def test_rejects_bad_evidence_and_nontrain():
    rows, prior, quarantine = fixture()
    options = dict(prior_sha256=digest(prior), quarantine_sha256=digest(quarantine),
                   assignment_sha256="assignment", size=6)
    with pytest.raises(ValueError):
        select_batch(rows, prior, quarantine, **(options | {"prior_sha256": "wrong"}))
    with pytest.raises(ValueError):
        select_batch(rows, prior, quarantine, **(options | {"assignment_sha256": "wrong"}))
    rows[2]["split"] = "test"
    with pytest.raises(ValueError):
        select_batch(rows, prior, quarantine, **options)
