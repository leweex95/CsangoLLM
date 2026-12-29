import json
import unittest
from pathlib import Path

from contracts.validate import check

FIX = Path(__file__).parent / "fixtures" / "contracts"

class ContractTests(unittest.TestCase):
    def test_valid(self):
        for file in sorted(FIX.glob("*.json")):
            if file.name == "invalid.json":
                continue
            with self.subTest(file=file.name):
                self.assertEqual(
                    check(file.stem, json.loads(file.read_text(encoding="utf-8-sig"))), []
                )

    def test_invalid(self):
        cases = json.loads((FIX / "invalid.json").read_text(encoding="utf-8-sig"))
        self.assertTrue(cases)
        for case in cases:
            with self.subTest(name=case["schema"]):
                self.assertTrue(check(case["schema"], case["value"]))

if __name__ == "__main__":
    unittest.main()

