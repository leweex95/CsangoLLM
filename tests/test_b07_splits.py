import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contracts.validate import check
from csango_llm.data.splits import (
    SplitConfig,
    check_descendants,
    partition,
    partition_source,
    write_release,
)


def pair(i, **changes):
    row = {
        "id": f"p{i}",
        "schema_version": "1.0.0",
        "source_id": "mock-source",
        "source_locator": f"mock:{i}",
        "lineage": [],
        "rights_ref": "mock-rights",
        "language": "hu",
        "dialect": "mock-northern",
        "settlement": "mock-village",
        "provenance_type": "attested",
        "document_group": f"doc{i}",
        "speaker_group": f"speaker{i}",
        "quality_status": "accepted",
        "hu": f"MOCK source {i:04d} " + chr(0x410 + i % 30) * 20,
        "cs_raw": f"MOCK target {i:04d} " + chr(0x440 + i % 30) * 20,
        "cs_text": f"MOCK target {i:04d} " + chr(0x440 + i % 30) * 20,
        "target_origin": "attested",
        "source_origin": "attested",
        "split": "train",
        "confidence": "low",
        "normalization_version": "mock",
    }
    return row | changes


class SplitTests(unittest.TestCase):
    def test_source_transcripts_without_translation(self):
        template = json.loads(
            (Path(__file__).parent / "fixtures/contracts/raw_transcript.json").read_text(
                encoding="utf-8-sig"
            )
        )
        rows = [
            template
            | {
                "id": f"mock-{i}",
                "source_locator": f"mock:{i}",
                "document_group": f"doc-{i}",
                "speaker_group": f"speaker-{i}",
                "readable": "MOCK " + chr(65 + i) * 20,
                "quality_status": "unreviewed",
                "provenance_type": "attested",
            }
            for i in range(5)
        ]
        result = partition_source(rows, "source-fixture")
        self.assertEqual(len(result.assignments), 5)
        self.assertEqual(result.manifest["input_kind"], "raw_transcript")
        self.assertEqual(result.audit["authentic_test_count"], 0)
        self.assertTrue(all(not check("split_assignment", a) for a in result.assignments))
        with self.assertRaisesRegex(ValueError, "input kind changed"):
            partition([pair(0)], "bad", frozen=result)

    def test_determinism_contract_and_files(self):
        rows = [pair(i) for i in range(25)]
        release = partition(rows, "fixture-v1")
        self.assertEqual(release, partition(rows[::-1], "fixture-v1"))
        self.assertTrue(all(not check("split_assignment", a) for a in release.assignments))
        self.assertTrue(all(release.audit["counts"][s] for s in ("train", "validation", "test")))
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "release"
            write_release(release, dest)
            for name, key in (
                ("split_assignment.jsonl", "assignment_sha256"),
                ("group_duplicate_audit.json", "audit_sha256"),
            ):
                self.assertEqual(
                    hashlib.sha256((dest / name).read_bytes()).hexdigest(), release.manifest[key]
                )
            with self.assertRaises(FileExistsError):
                write_release(release, dest)

    def test_transitive_groups_duplicates_and_missing(self):
        rows = [pair(i) for i in range(8)]
        rows[1]["speaker_group"] = rows[0]["speaker_group"]
        rows[2]["document_group"] = rows[1]["document_group"]
        rows[3]["hu"] = "  " + rows[2]["hu"].upper() + " "
        rows[4]["cs_text"] = rows[3]["cs_text"] + "!"
        rows[5].update(speaker_group=None, document_group=None)
        rows[6].update(speaker_group=None, document_group=None)
        rows[7]["quality_status"] = "uncertain"
        result = partition(rows, "fixture", session_groups={"p0": "session", "p5": "session"})
        a = {r["id"]: r for r in result.assignments}
        self.assertEqual(len({a[f"p{i}"]["group_id"] for i in range(5)}), 1)
        self.assertEqual(a["p0"]["group_id"], a["p5"]["group_id"])
        self.assertTrue(result.audit["exact_links"])
        self.assertTrue(result.audit["near_links"])
        self.assertEqual(result.audit["cross_split_groups"], [])
        self.assertEqual(result.audit["exclusions"][0]["id"], "p7")
        missing = partition(
            [pair(i, speaker_group=None, document_group=None) for i in range(4)], "missing"
        )
        self.assertEqual(missing.audit["group_count"], 1)
        self.assertFalse(missing.audit["minimum_groups_met"])
        mixed = partition([pair(0), pair(1, speaker_group=None, document_group=None)], "mixed")
        self.assertEqual(mixed.audit["group_count"], 1)

    def test_frozen_append_and_bridge(self):
        rows = [pair(i) for i in range(8)]
        first = partition(rows, "v1")
        appended = rows + [pair(9, speaker_group=rows[0]["speaker_group"])]
        second = partition(appended, "v2", frozen=first)
        old = {a["id"]: (a["group_id"], a["split"]) for a in first.assignments}
        new = {a["id"]: (a["group_id"], a["split"]) for a in second.assignments}
        self.assertTrue(all(new[i] == value for i, value in old.items()))
        self.assertEqual(new["p9"], new["p0"])
        with self.assertRaisesRegex(ValueError, "connect frozen"):
            partition(
                rows
                + [
                    pair(
                        10,
                        speaker_group=rows[0]["speaker_group"],
                        document_group=rows[1]["document_group"],
                    )
                ],
                "v2",
                frozen=first,
            )
        with self.assertRaisesRegex(ValueError, "changed or missing"):
            partition(rows[1:], "v2", frozen=first)

    def test_cross_source_duplicate_links(self):
        a = pair(0)
        b = pair(1, source_id="other", hu=a["hu"].upper())
        c = pair(2, source_id="third", cs_text=a["cs_text"] + "!")
        result = partition([a, b, c], "cross-source")
        self.assertEqual(len({r["group_id"] for r in result.assignments}), 1)
        self.assertTrue(result.audit["exact_links"])
        self.assertTrue(result.audit["near_links"])

    def test_descendants_and_invalid(self):
        assignments = [{"id": "a", "split": "train"}, {"id": "b", "split": "test"}]
        parents = {"s": ["a"], "t": ["s", "b"], "cycle": ["cycle"]}
        self.assertEqual(check_descendants(parents, assignments, ["s"]), [])
        self.assertEqual(
            check_descendants(parents, assignments, ["t", "missing", "cycle"]),
            ["cycle: cycle", "held-out ancestor: b", "unknown or parentless: missing"],
        )
        with self.assertRaises(ValueError):
            partition([pair(0), pair(0)], "v")
        with self.assertRaises(ValueError):
            SplitConfig(ratios=(0.5, 0.1, 0.1))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.jsonl"
            source.write_text(json.dumps(pair(0)) + "\n", encoding="utf-8")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "csango_llm.data.splits",
                    str(source),
                    str(root / "out"),
                    "--version",
                    "fixture",
                ],
                check=True,
            )
            self.assertTrue((root / "out" / "split_manifest.json").is_file())


if __name__ == "__main__":
    unittest.main()
