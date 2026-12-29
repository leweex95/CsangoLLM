import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csango_llm.data.connectors.moma.collect import VILLAGES, discover, fetch, main, parse_document


class MoMaTests(unittest.TestCase):
    def test_internal_research_export_keeps_rights_unverified(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                Path("artifacts").mkdir()
                with (
                    patch("sys.argv", ["collect", "--output", "artifacts/private",
                                       "--internal-research", "--limit", "1"]),
                    patch("csango_llm.data.connectors.moma.collect.discover",
                          return_value={"Jugán": ["m4_71/m4_71_01/index.html"]}),
                    patch("csango_llm.data.connectors.moma.collect.fetch",
                          return_value=b'<div id="hkszoveg"><p>Fixture</p></div>'),
                ):
                    main()
                record = (Path("artifacts/private/interviews.jsonl")
                          .read_text(encoding="utf-8"))
                self.assertIn('"training_authorization": "unverified"', record)
            finally:
                os.chdir(previous)

    def test_discovery_uses_index_links(self):
        def fake_get(path):
            folder = path.split("/")[0]
            return f"""<button onClick="winOpen('{folder}_02/index.html')">Open</button>""".encode()

        indexes = discover(fake_get)
        self.assertEqual([len(p) for p in indexes.values()], [1, 1, 1])
        self.assertEqual(indexes["Kelgyest"], ["m4_68/m4_68_02/index.html"])

    def test_document_preserves_layers_and_unknown_roles(self):
        html = b'<div id="hkszoveg"><p><span>Original</span> &amp; text</p><p>Next</p></div>'
        record = parse_document(html, "Jugán", "m4_71/m4_71_01/index.html")
        self.assertEqual(record["paragraphs"], ["Original & text", "Next"])
        self.assertEqual(record["document_group"], "m4_71_01")
        self.assertIsNone(record["speaker_group"])
        self.assertEqual(record["training_authorization"], "unverified")
        self.assertEqual(record, parse_document(html, "Jugán", "m4_71/m4_71_01/index.html"))

    def test_rejects_unexpected_paths_and_markup(self):
        with self.assertRaises(ValueError):
            fetch("../private")
        with self.assertRaises(ValueError):
            parse_document(b"<p>Outside</p>", "Jugán", "m4_71/m4_71_01/index.html")
        with self.assertRaises(ValueError):
            discover(lambda _: b"no links")
        self.assertEqual(len(VILLAGES), 3)
