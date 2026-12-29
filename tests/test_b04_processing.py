"""Artificial structural examples only; no corpus text."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contracts.validate import check
from csango_llm.data.processing.normalize import (
    candidates,
    clean,
    process,
    quarantine,
    verify_parents,
)
from csango_llm.data.processing.segment import segment


def record(ident="fixture:1", raw="Ʒő!  Ā?", annotations=None):
    return {"id": ident, "schema_version": "1.0.0", "source_id": "fixture:source",
            "source_locator": "fixture:page", "lineage": [], "rights_ref": "fixture:rights",
            "language": None, "dialect": None, "settlement": None,
            "provenance_type": "unknown", "document_group": "fixture:doc",
            "speaker_group": "fixture:person", "quality_status": "unreviewed",
            "raw": raw, "readable": None, "segments": annotations if annotations is not None
            else [{"start": 0, "end": len(raw), "annotation": None, "role": "speaker"}]}


def assignment(r, split="train", group="fixture:group"):
    fields = ("id", "schema_version", "source_id", "source_locator", "lineage", "rights_ref",
              "language", "dialect", "settlement", "provenance_type", "document_group",
              "speaker_group", "quality_status")
    return {**{k: r[k] for k in fields}, "group_id": group, "split": split,
            "dataset_version": "fixture:v1"}


class ProcessingTests(unittest.TestCase):
    def test_quarantine_descendants_and_checksum(self):
        root = record("root")
        child = record("child")
        child["lineage"] = ["root"]
        grandchild = record("grandchild")
        grandchild["lineage"] = ["child"]
        keep = record("keep")
        records = [root, child, grandchild, keep]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "quarantine.json"
            path.write_text(json.dumps({"excluded_ids": ["root"], "assignment_sha256": "abc"}),
                            encoding="utf-8")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            kept, splits, counts = quarantine(records, [assignment(r) for r in records],
                                               path, digest, "abc")
            self.assertEqual([r["id"] for r in kept], ["keep"])
            self.assertEqual([r["id"] for r in splits], ["keep"])
            self.assertEqual(counts["additional_descendants"], 2)
            with self.assertRaises(ValueError):
                quarantine(records, [], path, "wrong", "abc")

    def test_research_provenance(self):
        parent = record("parent", raw="abc xyz")
        child = record("child", raw="xyz")
        child.update(lineage=["parent"], source_locator="fixture:page#nfc-codepoints=4-7")
        self.assertEqual(verify_parents([child], [parent])["exact_parent_slices"], 1)
        child["raw"] = "bad"
        with self.assertRaises(ValueError):
            verify_parents([child], [parent])
        child["source_id"] = "moma"
        with self.assertRaises(ValueError):
            process([child], [assignment(child)], [{"id": "x"}], [],
                    research_authorization="fixture authorization")

    def test_offsets_punctuation_and_phonetics(self):
        r = record(raw="Ʒő!  Dr. Ā?  ɲa.")
        spans, rejected = candidates(r)
        self.assertEqual([s["cs_raw"] for s in spans], ["Ʒő!", "Dr. Ā?", "ɲa."])
        self.assertFalse(rejected)
        for s in spans:
            self.assertEqual(r["raw"][s["start"]:s["end"]], s["cs_raw"])
        self.assertEqual(clean("  o\u030b\tɲ  "), "ő ɲ")
        self.assertIn("uncertain", spans[0]["flags"])

    def test_annotations_and_no_loanword_filter(self):
        parts = ["A", "B", "C", "D", "E", "F", "loanword", "G"]
        raw = " ".join(parts)
        tags = ["interviewer", "romanian_only", "inaudible", "broken", "code_switch",
                "uncertain", None, "unrecognized"]
        annotations = []
        for i, (part, tag) in enumerate(zip(parts, tags, strict=True)):
            start = raw.index(part)
            annotations.append({"start": start, "end": start + len(part), "annotation": tag,
                                "role": "interviewer" if i == 0 else "speaker"})
        spans, rejects = candidates(record(raw=raw, annotations=annotations))
        self.assertEqual([r["reason"] for r in rejects],
                         ["interviewer", "romanian_only", "unclear", "broken"])
        self.assertEqual(spans[0]["flags"], ["code_switch", "uncertain"])
        self.assertEqual(spans[2]["cs_raw"], "loanword")
        self.assertIn("uncertain", spans[3]["flags"])
        marked = record(raw="(r abc)")
        self.assertEqual(candidates(marked)[1][0]["reason"], "romanian_only")
        self.assertEqual(candidates(record(raw="x @ y"))[1][0]["reason"], "unclear")

    def test_invalid_offsets_and_unannotated(self):
        with self.assertRaises(ValueError):
            segment("abc", [{"start": 0, "end": 4, "role": "speaker", "annotation": None}])
        with self.assertRaises(ValueError):
            segment("abc", [{"start": 1, "end": 3, "role": "speaker", "annotation": None},
                            {"start": 2, "end": 3, "role": "speaker", "annotation": None}])
        r = record(raw="abc", annotations=[])
        self.assertEqual(candidates(r)[1][0]["reason"], "unannotated")
        bad = record(raw="o\u030b")
        with self.assertRaises(ValueError):
            candidates(bad)  # A02 raw must already be NFC; do not shift offsets.

    def test_explicit_continuation(self):
        parts = [{"start": 0, "end": 2, "annotation": "source role 1", "role": "speaker"},
                 {"start": 3, "end": 5, "annotation": "source role 1|continuation",
                  "role": "speaker"}]
        spans, rejected = candidates(record(raw="ab cd", annotations=parts))
        self.assertEqual(spans[0]["cs_raw"], "ab cd")
        self.assertFalse(rejected)
        parts[1]["role"] = "interviewer"
        with self.assertRaises(ValueError):
            segment("ab cd", parts)

    def test_readable_only_when_aligned_and_no_target_rewrite(self):
        r = record(raw="Ʒő!  Ā?")
        r["readable"] = "different layer"
        spans, _ = candidates(r)
        self.assertFalse(spans[0]["readable_used"])
        self.assertEqual(spans[0]["cs_text"], "Ʒő!")
        one = record(raw="Ʒő!")
        one["readable"] = "Ʒő !"
        spans, _ = candidates(one)
        self.assertEqual(spans[0]["cs_raw"], "Ʒő!")
        self.assertEqual(spans[0]["cs_text"], "Ʒő !")

    def test_pairs_split_and_rights(self):
        r = record(raw="Ʒő!")
        a = {"id": "fixture:1:0-3", "hu": "MOCK_ONLY", "source_origin": "unknown",
             "confidence": "high"}
        result = process([r], [assignment(r, "validation")], [a], [], fixture=True)
        pair = result["sentence_pairs"][0]
        self.assertEqual(check("sentence_pair", pair), [])
        self.assertEqual(pair["split"], "validation")
        self.assertEqual(pair["confidence"], "low")
        self.assertEqual(pair["cs_raw"], r["raw"])
        hint = {"id": a["id"], "hu_hint": "  o\u030b  "}
        hinted = process([r], [assignment(r)], [hint], [], fixture=True)
        self.assertEqual(hinted["candidates"][0]["hu_hint"], "ő")
        self.assertFalse(hinted["sentence_pairs"])
        with self.assertRaises(ValueError):
            process([r], [assignment(r)], [a], [])
        receipt = json.loads(Path("tests/fixtures/contracts/source_registry.json").read_text())
        receipt.update(id=r["rights_ref"], source_locator=r["source_id"])
        for action in ("store", "distribute_data", "distribute_derivatives"):
            receipt["rights"][action] = {"value": "allowed", "evidence": "MOCK_ONLY",
                                         "evidence_date": "2026-01-01"}
        released = process([r], [assignment(r)], [a], [receipt])
        self.assertEqual(len(released["sentence_pairs"]), 1)
        receipt["rights"]["distribute_data"]["value"] = "unknown"
        with self.assertRaises(ValueError):
            process([r], [assignment(r)], [a], [receipt])
        with self.assertRaises(ValueError):
            process([r], [], [a], [], fixture=True)
        other = record("fixture:2", raw="Ʒő!")
        with self.assertRaises(ValueError):
            process([r, other], [assignment(r), assignment(other, "test", "other")], [], [],
                    fixture=True)
        with self.assertRaises(ValueError):
            process([r], [assignment(r)], [{**a, "id": "missing"}], [], fixture=True)
        bad = copy.deepcopy(assignment(r))
        bad["document_group"] = None
        with self.assertRaises(ValueError):
            process([r], [bad], [], [], fixture=True)

    def test_cli_deterministic(self):
        r = record(raw="Ʒő!")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, row in (("raw", r), ("assign", assignment(r))):
                data = json.dumps(row, ensure_ascii=False) + "\n"
                (root / name).write_text(data, encoding="utf-8")
            for out in ("one", "two"):
                subprocess.run([sys.executable, "-m", "csango_llm.data.processing.normalize",
                                "--raw", str(root / "raw"), "--assignments", str(root / "assign"),
                                "--output", str(root / out), "--fixture"], check=True)
            for name in ("manifest.json", "train/candidates.jsonl", "train/sentence_pairs.jsonl",
                         "train/rejections.jsonl", "test/sentence_pairs.jsonl"):
                self.assertEqual((root / "one" / name).read_bytes(),
                                 (root / "two" / name).read_bytes())
            self.assertEqual((root / "one" / "train/sentence_pairs.jsonl").read_bytes(), b"")

    def test_committed_fixture(self):
        fixture = Path("tests/fixtures/b04")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            subprocess.run([sys.executable, "-m", "csango_llm.data.processing.normalize",
                            "--raw", str(fixture / "raw.jsonl"),
                            "--assignments", str(fixture / "assignments.jsonl"),
                            "--alignments", str(fixture / "alignments.jsonl"),
                            "--output", str(output), "--fixture"], check=True)
            for expected in (fixture / "expected").rglob("*"):
                if expected.is_file():
                    actual = output / expected.relative_to(fixture / "expected")
                    # Git may check out text fixtures with CRLF on Windows.
                    canonical = expected.read_bytes().replace(b"\r\n", b"\n")
                    self.assertEqual(canonical, actual.read_bytes())
            pairs = (output / "train/sentence_pairs.jsonl").read_text(encoding="utf-8")
            self.assertEqual(check("sentence_pair", json.loads(pairs)), [])
