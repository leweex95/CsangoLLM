import unittest

from csango_llm.deployment.release_summary import summary


class SummaryTest(unittest.TestCase):
    def test_only_aggregate_fields(self):
        selection = {
            "decision": "retain_champion",
            "selected": None,
            "champion": "a" * 64,
            "count": 4,
            "groups": 2,
            "candidates": [],
            "private_text": "secret",
        }
        drift = {"new_version": "v1.1.0", "retrain": True, "source": "secret"}
        result = summary(selection, drift, {"status": "active", "release": "b" * 64})
        self.assertNotIn("secret", str(result))
        self.assertEqual(result["health"], "active")
        with self.assertRaises(ValueError):
            summary(selection | {"champion": "private text"}, drift, None)
        with self.assertRaises(ValueError):
            summary(selection, drift | {"retrain": "false"}, None)
