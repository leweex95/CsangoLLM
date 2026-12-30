"""Private local release packaging, activation and rollback."""

import hashlib
import json
import os
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from csango_llm.api.service import Service
from csango_llm.selection.gpu_inference import GpuInference

SMOKE = "A lámpa világít."


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def atomic(path: Path, payload: dict) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, sort_keys=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def package(root: Path, run: Path, decision: Path | None, *, bootstrap: bool = False) -> str:
    root, run = root.resolve(), run.resolve()
    if not run.is_relative_to(root):
        raise ValueError("run must be within private deployment storage")
    report_path = run / "training_report.json"
    report = json.loads(report_path.read_bytes())
    identity = sha(report_path)
    if bootstrap:
        if (root / "champion.json").exists():
            raise ValueError("bootstrap requires an empty champion")
        if decision is not None:
            if not decision.resolve().is_relative_to(root):
                raise ValueError("private bootstrap decision required")
            receipt = json.loads(decision.read_bytes())
            if (
                receipt.get("decision") != "promote_local"
                or receipt.get("selected") != identity
                or receipt.get("baseline_kind") != "unadapted_default"
            ):
                raise ValueError("candidate was not selected for bootstrap")
        decision_hash = sha(decision) if decision else None
        expected_champion = None
    else:
        if decision is None or not decision.resolve().is_relative_to(root):
            raise ValueError("private promotion decision required")
        receipt = json.loads(decision.read_bytes())
        if receipt.get("decision") != "promote_local" or receipt.get("selected") != identity:
            raise ValueError("candidate was not selected")
        champion = json.loads((root / "champion.json").read_bytes())["release"]
        previous = json.loads((root / "releases" / champion / "manifest.json").read_bytes())
        if receipt["champion"] != previous["model_identity"]:
            raise ValueError("decision compared a different champion")
        decision_hash = sha(decision)
        expected_champion = receipt["champion"]
    inventory = report["export_sha256"]
    if (
        not inventory
        or not {"adapter_config.json", "adapter_model.safetensors"} <= inventory.keys()
    ):
        raise ValueError("adapter inventory required")
    for name, expected in inventory.items():
        path = (run / "adapter" / name).resolve()
        if not path.is_relative_to(run / "adapter") or sha(path) != expected:
            raise ValueError("adapter checksum differs")
    manifest = {
        "schema_version": 1,
        "model_identity": identity,
        "run": str(run.relative_to(root)),
        "base_model": report["identity"]["config"]["model_id"],
        "base_revision": report["identity"]["config"]["revision"],
        "adapter_sha256": inventory,
        "runtime": report["versions"],
        "decision_sha256": decision_hash,
        "expected_champion": expected_champion,
    }
    encoded = json.dumps(manifest, sort_keys=True, allow_nan=False).encode()
    release = hashlib.sha256(encoded).hexdigest()
    folder = root / "releases" / release
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "manifest.json"
    if target.exists():
        if target.read_bytes() != encoded:
            raise ValueError("immutable release differs")
    else:
        with target.open("xb") as stream:
            stream.write(encoded)
    return release


def manifest(root: Path, release: str) -> dict:
    if len(release) != 64 or any(c not in "0123456789abcdef" for c in release):
        raise ValueError("invalid release identity")
    raw = (root / "releases" / release / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != release:
        raise ValueError("release manifest checksum differs")
    return json.loads(raw)


class Provider:
    is_mock = False
    model_id = "local-champion"

    def __init__(self, model: Any, identity: str):
        self.model, self.model_version = model, identity

    def available(self) -> bool:
        return True

    def translate(self, text: str, model: str | None = None) -> str:
        return self.model(text, {"max_new_tokens": 64, "do_sample": False})


def gpu_factory(root: Path, release: str) -> Provider:
    info = manifest(root, release)
    run = (root / info["run"]).resolve()
    if (
        not run.is_relative_to(root.resolve())
        or sha(run / "training_report.json") != info["model_identity"]
    ):
        raise ValueError("training report differs")
    return Provider(GpuInference(run), info["model_identity"])


class Champion:
    """Own the live provider and serialize pointer changes within the server process."""

    def __init__(self, root: Path, factory: Callable = gpu_factory):
        self.root, self.factory = root.resolve(), factory
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.provider: Any = None
        self.model_version = "unavailable"
        self.release: str | None = None
        self.previous: str | None = None
        pointer = self.root / "champion.json"
        if pointer.exists():
            saved = json.loads(pointer.read_bytes())
            self.release, self.previous = saved["release"], saved["previous"]
            self.provider = self.factory(self.root, self.release)
            self.smoke(self.provider)
            self.model_version = self.provider.model_version

    @staticmethod
    def smoke(provider: Any) -> None:
        service = Service(provider, timeout=120)
        try:
            status, body = service.translate({"text": SMOKE})
            if status != 200 or not body.get("translation"):
                raise RuntimeError("translation smoke failed")
        finally:
            service.close()

    is_mock = False
    model_id = "local-champion"

    def available(self) -> bool:
        with self.lock:
            return self.provider is not None

    def translate(self, text: str, model: str | None = None) -> str:
        with self.lock:
            if self.provider is None:
                raise RuntimeError("no champion")
            return self.provider.translate(text, model)

    def activate(self, release: str) -> dict:
        with self.lock:
            info = manifest(self.root, release)
            if release == self.release:
                return {"status": "unchanged", "release": release, "previous": self.previous}
            old = self.release
            try:
                current = manifest(self.root, old)["model_identity"] if old else None
                if release != self.previous and info["expected_champion"] != current:
                    raise ValueError("champion changed after selection")
                candidate = self.factory(self.root, release)
                self.smoke(candidate)
                atomic(self.root / "champion.json", {"release": release, "previous": old})
            except Exception:
                return {"status": "failed", "release": old, "attempted": release}
            self.provider, self.release, self.previous = candidate, release, old
            self.model_version = candidate.model_version
            return {"status": "active", "release": release, "previous": old}

    def rollback(self) -> dict:
        if not self.previous:
            raise ValueError("no previous release")
        return self.activate(self.previous)
