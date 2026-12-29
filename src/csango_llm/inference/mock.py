"""Explicit development fixture. Its output has no linguistic authority."""


class MockProvider:
    model_id = "mock-fixture"
    model_version = "fixture-v1"
    is_mock = True

    def available(self) -> bool:
        return True

    def translate(self, text: str, model: str | None = None) -> str:
        return "MOCK fixture translation"
