"""Artificial examples for the offline historical parser."""

import tempfile
import unittest
from pathlib import Path

from csango_llm.data.connectors.historical.parse import parse_tsv


class HistoricalParserTests(unittest.TestCase):
    def test_filter_and_preserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.tsv"
            path.write_text(
                "page\tplace\tform\tgloss\tgloss_language\tconfidence\n"
                "12\tSzab.\tMOCK_ő\tMOCK_gloss\tde\tlow\n"
                "12\tSzab.\tMOCK_ő\tMOCK_gloss\tde\tlow\n"
                "13\tKal.\tMOCK_other\tMOCK_gloss\tde\thigh\n",
                encoding="utf-8",
            )
            records, manifest = parse_tsv(path, "fixture")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["raw_form"], "MOCK_ő")
            self.assertEqual(records[0]["quality_status"], "uncertain")
            self.assertEqual(manifest["rejected"], {"duplicate_candidate": 1, "outside_scope": 1})
            self.assertEqual(manifest["accepted"], 0)
            self.assertEqual(parse_tsv(path, "fixture"), (records, manifest))

    def test_bad_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.tsv"
            path.write_text("form\nMOCK\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                parse_tsv(path, "fixture")
