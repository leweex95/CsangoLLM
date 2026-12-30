"""Adapter-serving startup tests with no model or GPU usage."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from csango_llm.inference.serve_adapter import build_service


class AdapterServingTest(unittest.TestCase):
    def test_requires_adapter(self):
        for config in (SimpleNamespace(adapter_dir=None, adapter_files=None),
                       SimpleNamespace(adapter_dir=Path("adapter"), adapter_files={})):
            with self.assertRaises(ValueError):
                build_service(config)

    def test_warms_real_provider_before_serving(self):
        config = SimpleNamespace(adapter_dir=Path("adapter"), adapter_files={"weights": "hash"})
        with patch("csango_llm.inference.serve_adapter.RealProvider") as provider:
            service = build_service(config)
            try:
                provider.assert_called_once_with(config)
                provider.return_value.warmup.assert_called_once_with()
                self.assertIs(service.provider, provider.return_value)
            finally:
                service.close()

    def test_failed_warmup_does_not_start_service(self):
        config = SimpleNamespace(adapter_dir=Path("adapter"), adapter_files={"weights": "hash"})
        with patch("csango_llm.inference.serve_adapter.RealProvider") as provider:
            provider.return_value.warmup.side_effect = RuntimeError("unavailable")
            with self.assertRaises(RuntimeError):
                build_service(config)

    def test_timeout_must_be_positive(self):
        config = SimpleNamespace(adapter_dir=Path("adapter"), adapter_files={"weights": "hash"})
        with self.assertRaises(ValueError):
            build_service(config, timeout=0)


if __name__ == "__main__":
    unittest.main()
