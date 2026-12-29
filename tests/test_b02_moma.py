import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contracts.validate import check
from csango_llm.data.connectors.moma.extract import (
    candidates,
    derive,
    discover,
    export,
    parse,
    segment,
    utterances,
)

PAGE = '<div id="hkszoveg"><p>MOCK_ONLY ő.</p><p>{-1 MOCK_ONLY?}</p></div>'.encode()
PATH = "m4_71/m4_71_01/index.html"


class B02Tests(unittest.TestCase):
    def test_index_and_unicode(self):
        indexes = discover(
            lambda p: f"winOpen('{p.split('/')[0]}_01/index.html')".encode()
        )
        self.assertEqual(len(indexes), 6)
        record = parse(PAGE, "Jugán", PATH)
        self.assertIn("ő", record["raw"])
        self.assertEqual(check("raw_transcript", record), [])
        self.assertEqual([s["role"] for s in record["segments"]], ["speaker", "interviewer"])
        for part in record["segments"]:
            self.assertTrue(record["raw"][part["start"]:part["end"]])

    def test_roles_filter_duplicates_and_invalid(self):
        record = parse(PAGE, "Jugán", PATH)
        rows, review = candidates([record, record])
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(review["duplicate_links"]), 1)
        self.assertEqual(review["rejections"]["excluded_role_or_annotation"], 2)
        self.assertEqual(segment("{2 MOCK_ONLY}")[0]["role"], "speaker")
        with self.assertRaises(ValueError):
            parse(PAGE, "Kelgyest", PATH)
        with self.assertRaises(ValueError):
            parse(b"<p>MOCK_ONLY</p>", "Jugán", PATH)

    def test_checkpoint_resume_and_corruption(self):
        indexes = {"Jugán": [PATH]}
        with tempfile.TemporaryDirectory() as tmp, patch(
            "csango_llm.data.connectors.moma.extract.get", return_value=PAGE
        ) as fetch:
            output = Path(tmp) / "export"
            first = export(indexes, output, 1, "MOCK_ONLY", False)
            second = export(indexes, output, 1, "MOCK_ONLY", True)
            self.assertEqual(first, second)
            self.assertEqual(fetch.call_count, 1)
            (output / "m4_71_01.html").write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                export(indexes, output, 1, "MOCK_ONLY", True)

    def test_utterance_conversion_and_receipt(self):
        record = parse(PAGE, "Jugán", PATH)
        rows = utterances([record, record])
        self.assertEqual(len(rows), 1)
        self.assertEqual(check("raw_transcript", rows[0]), [])
        self.assertEqual(rows[0]["lineage"], [record["id"]])
        self.assertEqual(rows[0]["quality_status"], "unreviewed")
        self.assertIsNone(rows[0]["readable"])
        with tempfile.TemporaryDirectory() as tmp, patch(
            "csango_llm.data.connectors.moma.extract.get", return_value=PAGE
        ):
            output = Path(tmp) / "export"
            export({"Jugán": [PATH]}, output, 1, "MOCK_ONLY", False)
            self.assertEqual(derive(output), derive(output))
            (output / "raw_moma.jsonl").write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                derive(output)
