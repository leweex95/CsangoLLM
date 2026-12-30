"""Inference boundary shared by the API and local model adapters."""

from typing import Protocol


class Provider(Protocol):
    model_id: str
    model_version: str
    is_mock: bool

    def available(self) -> bool: ...

    def translate(self, text: str, model: str | None = None) -> str: ...
