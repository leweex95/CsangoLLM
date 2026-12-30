"""Synthetic tests for the private V1 research adapter."""

import unittest

from csango_llm.data.processing.v1_research import anchor, model_text, prepare


def fixture():
    studio = {
        "lexicon": [{"id": "c1", "source": "alma"}],
        "entries": {
            "c1": {"status": "reviewed", "tags": [], "translation": "alma", "review_basis": "bulk"}
        },
    }
    candidate = {
        "id": "c1",
        "record_id": "r1",
        "group_id": "g1",
        "split": "train",
        "document_group": "d1",
        "speaker_group": "s1",
        "source_id": "moma",
        "rights_ref": "moma",
        "source_locator": "fixture:1",
        "lineage": [],
        "cs_text": "alma",
    }
    assignment = {
        k: candidate[k]
        for k in (
            "group_id",
            "document_group",
            "speaker_group",
            "source_id",
            "rights_ref",
            "source_locator",
            "split",
        )
    }
    assignment["id"] = "r1"
    registry = {
        "id": "moma",
        "rights": {
            k: {"value": "allowed", "evidence": "fixture", "evidence_date": "2026-01-01"}
            for k in ("store", "train")
        },
    }
    return studio, [candidate], [assignment], {"excluded_ids": ["other"]}, registry


class ResearchTest(unittest.TestCase):
    def test_weak_status_and_quarantine(self):
        studio, candidates, assignments, quarantine, registry = fixture()
        rows, report = prepare(studio, candidates, assignments, quarantine, registry)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["label_strength"], "weak")
        self.assertFalse(report["independent_validation"])
        quarantine["excluded_ids"] = ["r1"]
        self.assertEqual(prepare(studio, candidates, assignments, quarantine, registry)[0], [])

    def test_cross_split_and_rights_fail_closed(self):
        studio, candidates, assignments, quarantine, registry = fixture()
        assignments.append(assignments[0] | {"id": "r2", "split": "test"})
        with self.assertRaises(ValueError):
            prepare(studio, candidates, assignments, quarantine, registry)
        assignments.pop()
        registry["rights"]["train"]["value"] = "unknown"
        with self.assertRaises(ValueError):
            prepare(studio, candidates, assignments, quarantine, registry)

    def test_tag_and_source_mismatch(self):
        studio, candidates, assignments, quarantine, registry = fixture()
        studio["entries"]["c1"]["tags"] = ["romanian"]
        self.assertEqual(prepare(studio, candidates, assignments, quarantine, registry)[0], [])
        studio["entries"]["c1"]["tags"] = []
        studio["lexicon"][0]["source"] = "different"
        self.assertEqual(prepare(studio, candidates, assignments, quarantine, registry)[0], [])

    def test_editorial_brackets(self):
        self.assertEqual(anchor("alma [word]"), anchor("alma"))
        self.assertEqual(model_text("alma [word]."), "alma.")
        self.assertEqual(model_text("alma | ə."), "alma.")
        for text in ("[only]", "ab[cd]", "a [b", "[a [b]]", "ə."):
            with self.assertRaises(ValueError):
                model_text(text)


if __name__ == "__main__":
    unittest.main()
