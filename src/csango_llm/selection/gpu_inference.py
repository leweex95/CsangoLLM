"""Offline inference for pinned base models and checksum-verified adapters."""

import ctypes
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

from csango_llm.training.research_qlora import messages, sha256

GIB = 1024 ** 3


def available_memory() -> int:
    """Return available physical memory, or fail closed on unsupported hosts."""
    if sys.platform == "win32":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                ("total_phys", ctypes.c_ulonglong), ("avail_phys", ctypes.c_ulonglong),
                ("total_page", ctypes.c_ulonglong), ("avail_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong), ("avail_virtual", ctypes.c_ulonglong),
                ("avail_extended", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        kernel = ctypes.windll.kernel32
        if not kernel.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise RuntimeError("available memory could not be determined")
        return int(status.avail_phys)
    try:
        return int(os.sysconf("SC_AVPHYS_PAGES")) * int(os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError, OSError, ValueError) as exc:
        raise RuntimeError("available memory could not be determined") from exc


def require_cpu_capacity(config: dict) -> None:
    from csango_llm.orchestration.runner import MODELS

    # Float32 weights plus conservative generation and loading headroom.
    minimum = {MODELS["qwen17"]: 10 * GIB, MODELS["qwen4"]: 24 * GIB}
    identity = (config["model_id"], config["revision"])
    if identity not in minimum:
        raise ValueError("CPU serving requires a supported pinned Qwen checkpoint")
    if available_memory() < minimum[identity]:
        raise RuntimeError("insufficient available RAM for CPU serving")



class BaseInference:
    def __init__(self, config: dict, device: int | None = None):
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        import torch  # pyright: ignore[reportMissingImports]
        from transformers import (  # pyright: ignore[reportMissingImports]
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
        )

        cuda = torch.cuda.is_available()
        if device is not None and (type(device) is not int or device < 0):
            raise ValueError("invalid CUDA device")
        if device is not None and not cuda:
            raise RuntimeError("CUDA required for an explicit CUDA device")
        if cuda and device is not None and device >= torch.cuda.device_count():
            raise ValueError("CUDA device unavailable")
        self.torch = torch
        self.cpu = not cuda
        self.device = (device if device is not None else 0) if cuda else None
        self.target = f"cuda:{self.device}" if cuda else "cpu"
        if self.cpu:
            require_cpu_capacity(config)
            torch.set_num_threads(min(4, os.cpu_count() or 1))
        self.tokenizer = AutoTokenizer.from_pretrained(
            config["model_id"],
            revision=config["revision"],
            local_files_only=True,
            trust_remote_code=False,
        )
        options: dict[str, Any] = {
            "revision": config["revision"],
            "local_files_only": True,
            "trust_remote_code": False,
        }
        if cuda:
            quant = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16,
            )
            options.update(quantization_config=quant, device_map={"": self.device},
                           torch_dtype=torch.float16)
        else:
            options["torch_dtype"] = torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(config["model_id"], **options).eval()
        identity = ["unadapted", config["model_id"], config["revision"]]
        self.identity = hashlib.sha256(json.dumps(identity).encode()).hexdigest()

    def __call__(self, prompt: str, decoding: dict) -> str:
        if set(decoding) != {"max_new_tokens", "do_sample"} or decoding["do_sample"] is not False:
            raise ValueError("deterministic decoding settings required")
        limit = 128 if self.cpu else 512
        if (type(decoding["max_new_tokens"]) is not int
                or not 1 <= decoding["max_new_tokens"] <= limit):
            raise ValueError("invalid generation length")
        inputs = self.tokenizer.apply_chat_template(
            messages(prompt),
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
            return_tensors="pt",
        ).to(self.target)
        if self.cpu and inputs.shape[-1] > 1024:
            raise ValueError("CPU input exceeds token limit")
        with self.torch.inference_mode():
            output = self.model.generate(inputs, **decoding)
        return self.tokenizer.decode(
            output[0, inputs.shape[-1] :], skip_special_tokens=True
        ).strip()


class GpuInference(BaseInference):
    def __init__(self, run: Path, device: int | None = None):
        report = json.loads((run / "training_report.json").read_bytes())
        inventory = report["export_sha256"]
        if (
            not inventory
            or not {"adapter_config.json", "adapter_model.safetensors"} <= inventory.keys()
        ):
            raise ValueError("adapter inventory required")
        for name, expected in inventory.items():
            path = (run / "adapter" / name).resolve()
            if not path.is_relative_to((run / "adapter").resolve()) or sha256(path) != expected:
                raise ValueError("adapter checksum differs")
        super().__init__(report["identity"]["config"], device)
        from peft import PeftModel  # pyright: ignore[reportMissingImports]

        self.model = PeftModel.from_pretrained(
            self.model, run / "adapter", local_files_only=True
        ).eval()
        self.identity = sha256(run / "training_report.json")
