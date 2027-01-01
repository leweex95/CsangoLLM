"""Local QLoRA inference with pinned identity and verified artifact files."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from csango_llm.training.qlora import messages


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class RuntimeConfig:
    model_id: str
    revision: str
    base_dir: Path
    base_files: dict[str, str]
    adapter_dir: Path | None = None
    adapter_files: dict[str, str] | None = None
    max_input_tokens: int = 1024
    max_new_tokens: int = 256
    runtime: str = "nf4"

    @classmethod
    def from_manifest(cls, path: Path, selection: Path, slot: str = "primary") -> RuntimeConfig:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if slot not in ("primary", "fallback"):
            raise ValueError("unknown model slot")
        primary = json.loads(selection.read_text(encoding="utf-8"))[slot]
        allowed = {"model_id", "revision", "base_dir", "base_files", "adapter_dir",
                   "adapter_files", "max_input_tokens", "max_new_tokens", "runtime"}
        if set(doc) - allowed:
            raise ValueError("unknown runtime manifest fields")
        if (doc["model_id"], doc["revision"]) != (primary["model_id"], primary["revision"]):
            raise ValueError("model differs from E01 selection")
        root = path.parent.resolve()

        def local_dir(value: str) -> Path:
            relative = Path(value)
            resolved = (root / relative).resolve()
            if (
                relative.is_absolute() or ".." in relative.parts
                or not resolved.is_relative_to(root)
            ):
                raise ValueError("artifact directory must be inside manifest directory")
            return resolved

        doc["base_dir"] = local_dir(doc["base_dir"])
        if doc.get("adapter_dir") is not None:
            doc["adapter_dir"] = local_dir(doc["adapter_dir"])
        return cls(**doc)

    def verify(self) -> None:
        if not re.fullmatch(r"[a-f0-9]{40}", self.revision) or self.runtime != "nf4":
            raise ValueError("immutable revision and NF4 runtime required")
        if not 1 <= self.max_input_tokens <= 8192 or not 1 <= self.max_new_tokens <= 1024:
            raise ValueError("invalid token bounds")
        self._verify_directory(self.base_dir, self.base_files)
        if not {"config.json", "tokenizer_config.json"}.issubset(self.base_files):
            raise ValueError("base configuration and tokenizer are required")
        if not any(name.endswith(".safetensors") for name in self.base_files):
            raise ValueError("base safetensors are required")
        if bool(self.adapter_dir) != bool(self.adapter_files):
            raise ValueError("adapter directory and hashes must be supplied together")
        if self.adapter_dir and self.adapter_files:
            self._verify_directory(self.adapter_dir, self.adapter_files)
            required = {"adapter_config.json", "adapter_model.safetensors"}
            if not required.issubset(self.adapter_files):
                raise ValueError("adapter configuration and weights are required")
            adapter = json.loads((self.adapter_dir / "adapter_config.json").read_text("utf-8"))
            base = adapter.get("base_model_name_or_path")
            if base not in (self.model_id, str(self.base_dir)):
                raise ValueError("adapter base model mismatch")
            if adapter.get("revision") not in (None, self.revision):
                raise ValueError("adapter revision mismatch")

    @staticmethod
    def _verify_directory(directory: Path, hashes: dict[str, str]) -> None:
        root = directory.resolve()
        if not root.is_dir() or not hashes:
            raise ValueError("missing model artifacts")
        actual = set()
        for path in root.rglob("*"):
            if path.is_file():
                if not path.resolve().is_relative_to(root):
                    raise ValueError("artifact escapes directory")
                actual.add(path.relative_to(root).as_posix())
        if actual != set(hashes):
            raise ValueError("artifact inventory mismatch")
        for name, digest in hashes.items():
            if not re.fullmatch(r"[a-f0-9]{64}", digest) or file_hash(root / name) != digest:
                raise ValueError("artifact checksum mismatch")


class Backend(Protocol):
    def translate(self, text: str) -> str: ...


class HFBackend:
    def __init__(self, config: RuntimeConfig):
        import torch  # pyright: ignore[reportMissingImports]
        from transformers import (  # pyright: ignore[reportMissingImports]
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
        )

        if not torch.cuda.is_available():
            raise RuntimeError("NF4 inference requires CUDA")
        self.torch = torch
        self.config = config
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(config.base_dir), local_files_only=True, trust_remote_code=False
        )
        quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                   bnb_4bit_use_double_quant=True,
                                   bnb_4bit_compute_dtype=torch.float16)
        model = AutoModelForCausalLM.from_pretrained(
            str(config.base_dir), local_files_only=True, trust_remote_code=False,
            quantization_config=quant, device_map={"": 0}, torch_dtype=torch.float16
        )
        if config.adapter_dir:
            from peft import PeftModel  # pyright: ignore[reportMissingImports]

            model = PeftModel.from_pretrained(model, str(config.adapter_dir), local_files_only=True)
        self.model = model.eval()
        limit = self.model.config.max_position_embeddings
        if config.max_input_tokens + config.max_new_tokens > limit:
            raise ValueError("configured token limits exceed model context")

    def translate(self, text: str) -> str:
        tokens = self.tokenizer.apply_chat_template(
            messages(text), tokenize=True, add_generation_prompt=True,
            enable_thinking=False, return_tensors="pt"
        )
        if tokens.shape[-1] > self.config.max_input_tokens:
            raise ValueError("input exceeds token limit")
        tokens = tokens.to(self.model.device)
        with self.torch.inference_mode():
            output = self.model.generate(
                tokens, do_sample=False, max_new_tokens=self.config.max_new_tokens,
                pad_token_id=self.tokenizer.eos_token_id
            )
        return self.tokenizer.decode(output[0, tokens.shape[-1]:], skip_special_tokens=True).strip()


class RealProvider:
    """Load once under a lock. Call warmup before exposing the API as healthy."""

    is_mock = False

    def __init__(
        self, config: RuntimeConfig, factory: Callable[[RuntimeConfig], Backend] = HFBackend
    ):
        self.config = config
        self.model_id = config.model_id
        adapter_digest = hashlib.sha256(
            json.dumps(config.adapter_files, sort_keys=True).encode()
        ).hexdigest()[:12] if config.adapter_files else None
        self.model_version = config.revision + (f"+{adapter_digest}" if adapter_digest else "")
        self.factory = factory
        self.backend: Backend | None = None
        self.lock = threading.Lock()

    def available(self) -> bool:
        return self.backend is not None

    def load(self) -> None:
        with self.lock:
            if self.backend is None:
                self.config.verify()
                self.backend = self.factory(self.config)

    def translate(self, text: str, model: str | None = None) -> str:
        if model not in (None, self.model_id) or not text.strip():
            raise ValueError("invalid model or text")
        self.load()
        with self.lock:
            if self.backend is None:
                raise RuntimeError("model unavailable")
            result = self.backend.translate(text)
        if not result.strip():
            raise RuntimeError("model returned empty translation")
        return result.strip()

    def warmup(self) -> None:
        try:
            self.translate("Szia!")
        except Exception:
            with self.lock:
                self.backend = None
            raise
