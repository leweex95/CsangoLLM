"""Deterministic open-weight translation provider using the training chat prompt."""

import re
import time
from dataclasses import dataclass
from typing import Any

from csango_llm.training.qlora import Config, messages


def clean_translation(text: str) -> str:
    """Remove surrounding whitespace and a single presentation fence."""
    text = text.strip()
    match = re.fullmatch(r"```[^\n]*\n(.*?)\n```", text, flags=re.DOTALL)
    return match.group(1).strip() if match else text


@dataclass(frozen=True)
class Prediction:
    text: str
    latency_ms: float
    generated_tokens: int


class OpenBaseProvider:
    """Load a pinned HF checkpoint on CPU or as NF4 on one CUDA device."""

    def __init__(self, config: Config, runtime: str = "cpu", max_new_tokens: int = 128):
        import torch  # pyright: ignore[reportMissingImports]
        from transformers import (  # pyright: ignore[reportMissingImports]
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
        )

        config.validate()
        if runtime not in {"cpu", "nf4"} or max_new_tokens < 1:
            raise ValueError("Invalid runtime or generation limit")
        if runtime == "nf4" and not torch.cuda.is_available():
            raise RuntimeError("NF4 requires CUDA")
        options: dict[str, Any] = {"revision": config.revision, "trust_remote_code": False}
        self.tokenizer = AutoTokenizer.from_pretrained(config.model_id, **options)
        if runtime == "nf4":
            options.update(device_map={"": 0}, torch_dtype=torch.float16,
                           quantization_config=BitsAndBytesConfig(
                               load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=torch.float16))
        else:
            options["torch_dtype"] = torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(config.model_id, **options).eval()
        self.config = config
        self.runtime = runtime
        self.max_new_tokens = max_new_tokens

    def predict(self, text: str) -> Prediction:
        import torch  # pyright: ignore[reportMissingImports]

        if not text.strip():
            raise ValueError("Empty input")
        inputs = self.tokenizer.apply_chat_template(
            messages(text), tokenize=True, add_generation_prompt=True,
            enable_thinking=False, return_tensors="pt").to(self.model.device)
        if inputs.shape[-1] + self.max_new_tokens > self.model.config.max_position_embeddings:
            raise ValueError("Input exceeds model context")
        if self.runtime == "nf4":
            torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            output = self.model.generate(
                inputs, do_sample=False, max_new_tokens=self.max_new_tokens,
                pad_token_id=self.tokenizer.eos_token_id)
        if self.runtime == "nf4":
            torch.cuda.synchronize()
        latency = (time.perf_counter() - start) * 1000
        tokens = output[0, inputs.shape[-1]:]
        text = clean_translation(self.tokenizer.decode(tokens, skip_special_tokens=True))
        if not text:
            raise RuntimeError("Model produced an empty translation")
        return Prediction(text, round(latency, 3), len(tokens))
