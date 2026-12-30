import json
import unittest

from csango_llm.data.processing.v1_research import sha
from csango_llm.data.releases.paired_snapshot import build, encode


def fixture():
    def row(ident, split):
        return {
            "id": ident,
            "record_id": "r-" + ident,
            "group_id": "g-" + ident,
            "document_group": "d-" + ident,
            "speaker_group": "s-" + ident,
            "source_id": "moma",
            "rights_ref": "moma",
            "source_locator": "fixture",
            "lineage": [],
            "split": split,
            "cs_text": "target " + ident,
        }

    def studio(r):
        return {
            "lexicon": [{"id": r["id"], "source": r["cs_text"]}],
            "entries": {
                r["id"]: {"status": "reviewed", "tags": [], "translation": "input " + r["id"]}
            },
        }

    train, val = row("a", "train"), row("b", "validation")
    assignments = [
        {k: v for k, v in r.items() if k != "cs_text"} | {"id": r["record_id"]}
        for r in (train, val)
    ]
    inputs = {
        "train_candidates": encode([train]),
        "validation_candidates": encode([val]),
        "train_studio": json.dumps(studio(train)).encode(),
        "validation_studio": json.dumps(studio(val)).encode(),
        "assignments": encode(assignments),
        "registry": json.dumps(
            {
                "id": "moma",
                "rights": {
                    k: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
                    for k in ("store", "train", "evaluate")
                },
            }
        ).encode(),
    }
    inputs["manifest"] = json.dumps(
        {
            "mode": "research",
            "sha256": {
                "train/candidates.jsonl": sha(inputs["train_candidates"]),
                "validation/candidates.jsonl": sha(inputs["validation_candidates"]),
            },
        }
    ).encode()
    inputs["quarantine"] = json.dumps(
        {"assignment_sha256": sha(inputs["assignments"]), "excluded_ids": ["excluded"]}
    ).encode()
    return inputs


class SnapshotTest(unittest.TestCase):
    def test_append_preserves_old_assignments(self):
        inputs = fixture()
        pin = sha(inputs["quarantine"])
        files, manifest = build(inputs, "v1.0.0", pin)
        previous = files | {
            "manifest": json.dumps(manifest).encode(),
            "assignments": inputs["assignments"],
            "quarantine": inputs["quarantine"],
        }
        records = [json.loads(line) for line in inputs["assignments"].splitlines()]
        records.append(
            records[0]
            | {
                "id": "new",
                "group_id": "new-group",
                "document_group": "new-doc",
                "speaker_group": "new-speaker",
            }
        )
        inputs["assignments"] = encode(records)
        inputs["quarantine"] = json.dumps(
            {"assignment_sha256": sha(inputs["assignments"]), "excluded_ids": ["excluded"]}
        ).encode()
        build(inputs, "v1.1.0", sha(inputs["quarantine"]), previous)
        records[0]["split"] = "test"
        inputs["assignments"] = encode(records)
        inputs["quarantine"] = json.dumps(
            {"assignment_sha256": sha(inputs["assignments"]), "excluded_ids": ["excluded"]}
        ).encode()
        with self.assertRaises(ValueError):
            build(inputs, "v1.1.0", sha(inputs["quarantine"]), previous)

    def test_paired_version_and_delta(self):
        inputs = fixture()
        pin = sha(inputs["quarantine"])
        files, manifest = build(inputs, "v1.0.0", pin)
        self.assertEqual(manifest["counts"], {"train": 1, "validation": 1})
        self.assertFalse(manifest["test_payload_accessed"])
        previous = files | {"manifest": json.dumps(manifest).encode()}
        studio = json.loads(inputs["train_studio"])
        studio["entries"]["a"]["translation"] = "corrected"
        inputs["train_studio"] = json.dumps(studio).encode()
        _, updated = build(inputs, "v1.1.0", pin, previous)
        self.assertEqual(updated["delta"]["train"]["changed"], 1)
        with self.assertRaises(ValueError):
            build(inputs, "v1.0.0", pin, previous)

    def test_rejects_bad_pins_and_unknown_ids(self):
        inputs = fixture()
        with self.assertRaises(ValueError):
            build(inputs, "v1.0.0", "bad")
        studio = json.loads(inputs["validation_studio"])
        studio["lexicon"][0]["id"] = "unknown"
        inputs["validation_studio"] = json.dumps(studio).encode()
        with self.assertRaises(ValueError):
            build(inputs, "v1.0.0", sha(inputs["quarantine"]))

    def test_train_only(self):
        inputs = fixture()
        del inputs["validation_studio"]
        del inputs["validation_candidates"]
        _, receipt = build(inputs, "v1.0.0", sha(inputs["quarantine"]))
        self.assertEqual(receipt["counts"]["validation"], 0)
        self.assertFalse(receipt["validation_paired"])
