"""Synthetic tests for the metadata-only dataset summary."""

import json

import pytest

from csango_llm.dataset_summary import sha, summarize


def packed(value):
    return json.dumps(value, sort_keys=True).encode()


def inputs(*, bad_group=False, quarantine_link=True, extra=False):
    rows = [
        {"id": "a", "split": "train", "group_id": "ga", "dataset_version": "b07-v2"},
        {"id": "b", "split": "validation", "group_id": "ga" if bad_group else "gb",
         "dataset_version": "b07-v2"},
        {"id": "c", "split": "test", "group_id": "gc", "dataset_version": "b07-v2"},
    ]
    if extra:
        rows[0]["text"] = "private payload"
    assignments = b"".join(packed(row) + b"\n" for row in rows)
    audit = packed({
        "counts": {"train": 1, "validation": 1, "test": 1},
        "exact_links": [], "near_links": [], "review_candidates": [["a", "c", 0.85]],
        "cross_split_review_candidates": [["a", "c", 0.85]],
    })
    manifest = packed({"input_kind": "raw_transcript", "dataset_version": "b07-v2",
                       "assignment_sha256": sha(assignments), "audit_sha256": sha(audit),
                       "sessions": {}})
    quarantine = packed({"assignment_sha256": sha(assignments),
                         "excluded_ids": ["a", "c"] if quarantine_link else []})
    return assignments, manifest, audit, quarantine


def run(parts):
    return summarize(*parts, manifest_sha256=sha(parts[1]), quarantine_sha256=sha(parts[3]),
                     generated_at="2026-12-30T12:00:00Z")


def test_source_counts_and_no_payloads():
    result = run(inputs())
    assert result["basis"] == "source_candidates"
    assert result["source_count"] == 3 and result["quarantined"] == 2
    assert result["splits"]["validation"] == {"count": 1, "lengths": None, "origins": None}
    assert result["splits"]["test"]["count"] == 0
    assert "private" not in json.dumps(result)


@pytest.mark.parametrize("options", [{"bad_group": True}, {"quarantine_link": False},
                                     {"extra": True}])
def test_rejects_leakage_and_payloads(options):
    with pytest.raises(ValueError):
        run(inputs(**options))


def test_rejects_modified_metadata():
    parts = inputs()
    with pytest.raises(ValueError, match="checksum"):
        summarize(*parts, manifest_sha256="0" * 64, quarantine_sha256=sha(parts[3]),
                  generated_at="2026-12-30T12:00:00Z")
