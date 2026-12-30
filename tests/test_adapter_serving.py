"""Adapter-serving startup tests with no model or GPU usage."""

import unittest
from pathlib import Path
from unittest.mock import patch

from csango_llm.inference.real import RuntimeConfig
from csango_llm.inference.serve_adapter import build_service


def fixture_config(adapter: bool = True) -> RuntimeConfig:
    return RuntimeConfig(model_id="fixture", revision="a" * 40, base_dir=Path("base"),
                         base_files={}, adapter_dir=Path("adapter") if adapter else None,
                         adapter_files={"weights": "hash"} if adapter else None)


class AdapterServingTest(unittest.TestCase):
    def test_requires_adapter(self):
        for config in (fixture_config(False),):
            with self.assertRaises(ValueError):
                build_service(config)

    def test_warms_real_provider_before_serving(self):
        config = fixture_config()
        with patch("csango_llm.inference.serve_adapter.RealProvider") as provider:
            provider.return_value.is_mock = False
            service = build_service(config)
            try:
                provider.assert_called_once_with(config)
                provider.return_value.warmup.assert_called_once_with()
                self.assertIs(service.provider, provider.return_value)
            finally:
                service.close()

    def test_failed_warmup_does_not_start_service(self):
        config = fixture_config()
        with patch("csango_llm.inference.serve_adapter.RealProvider") as provider:
            provider.return_value.warmup.side_effect = RuntimeError("unavailable")
            with self.assertRaises(RuntimeError):
                build_service(config)

    def test_timeout_must_be_positive(self):
        config = fixture_config()
        with self.assertRaises(ValueError):
            build_service(config, timeout=0)


if __name__ == "__main__":
    unittest.main()
