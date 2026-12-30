import json
import tempfile
import unittest
from pathlib import Path

from csango_llm.data.processing.v1_research import sha
from csango_llm.selection.promotion import collect, compare


def fixture(root: Path, groups: int = 2) -> None:
    root.mkdir()
    files = {}
    for split in ("train", "validation"):
        rows = [
            {
                "id": f"{split}-{i}",
                "group_id": f"{split}-{i % groups}",
                "split": split,
                "hu": f"{split} source {i}",
                "cs_text": f"target example {i}"
                if split == "validation"
                else f"training target {i}",
                "label_strength": "weak",
                "settlement": "village",
            }
            for i in range(4)
        ]
        raw = "".join(json.dumps(r) + "\n" for r in rows).encode()
        (root / f"{split}.jsonl").write_bytes(raw)
        files[split] = sha(raw)
    (root / "manifest.json").write_text(
        json.dumps(
            {
                "kind": "private_weak_research",
                "version": "v1.0.0",
                "sha256": files,
                "counts": {"train": 4, "validation": 4},
                "test_payload_accessed": False,
            }
        ),
        encoding="utf-8",
    )


class PromotionTest(unittest.TestCase):
    def test_paired_decision(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "snapshot"
            fixture(root)
            protocol = {"prompt": "Translate {source}", "decoding": {"do_sample": False}}
            policy = {"minimum_gain": 1, "bootstrap": 100, "seed": 42}
            base = collect(root, "base", protocol, lambda p, c: "wrong")
            good = collect(root, "good", protocol, lambda p, c: "target example " + p[-1])
            result = compare(root, base, [good], policy)
            self.assertEqual(result["selected"], "good")
            self.assertEqual(
                compare(root, base, [base | {"model_identity": "tie"}], policy)["decision"],
                "retain_champion",
            )
            bad = collect(root, "failed", protocol, lambda p, c: "")
            self.assertIsNone(compare(root, base, [bad], policy)["selected"])
            with self.assertRaises(ValueError):
                compare(root, base, [good | {"protocol": {}}], policy)
            with self.assertRaises(ValueError):
                compare(root, base, [good | {"records": good["records"][:-1]}], policy)

    def test_one_group_holds(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "snapshot"
            fixture(root, groups=1)
            protocol = {"prompt": "{source}", "decoding": {}}
            base = collect(root, "base", protocol, lambda p, c: "")
            candidate = collect(root, "candidate", protocol, lambda p, c: "target example " + p[-1])
            result = compare(
                root, base, [candidate], {"minimum_gain": 1, "bootstrap": 100, "seed": 42}
            )
            self.assertEqual(result["decision"], "retain_champion")
            self.assertEqual(result["candidates"][0]["interval_95"], [None, None])
