"""Mirror local release manifests and adapters to a loopback MLflow registry."""

import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from csango_llm.deployment.local import manifest, sha

MODEL_NAME = "CsangoLLM-translation"


def sync(root: Path, release: str, uri: str, *, champion: bool = False) -> dict:
    parsed = urlparse(uri)
    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("MLflow must be a loopback HTTP service")
    info = manifest(root, release)
    run = (root / info["run"]).resolve()
    if (
        not run.is_relative_to(root.resolve())
        or sha(run / "training_report.json") != info["model_identity"]
    ):
        raise ValueError("invalid private run")
    for name, expected in info["adapter_sha256"].items():
        path = (run / "adapter" / name).resolve()
        if not path.is_relative_to(run / "adapter") or sha(path) != expected:
            raise ValueError("adapter checksum differs")
    import mlflow  # pyright: ignore[reportMissingImports]
    from mlflow import (  # pyright: ignore[reportMissingImports]
        MlflowClient,  # pyright: ignore[reportMissingImports]
        log_artifact,
        log_artifacts,
        log_params,
        set_tags,
        start_run,
    )

    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    client = MlflowClient(tracking_uri=uri, registry_uri=uri)
    try:
        client.get_registered_model(MODEL_NAME)
    except Exception as exc:
        if getattr(exc, "error_code", None) != "RESOURCE_DOES_NOT_EXIST":
            raise
        client.create_registered_model(MODEL_NAME)
    versions = client.search_model_versions(f"name = '{MODEL_NAME}'")
    version = next((v for v in versions if v.tags.get("release_sha256") == release), None)
    if version is None:
        with start_run(run_name=release[:12]) as active:
            log_params({"base_model": info["base_model"], "base_revision": info["base_revision"]})
            set_tags({"release_sha256": release})
            log_artifacts(str(run / "adapter"), artifact_path="adapter")
            log_artifact(str(root / "releases" / release / "manifest.json"))
            log_artifact(str(run / "training_report.json"))
            run_id = active.info.run_id
        version = client.create_model_version(
            MODEL_NAME,
            f"runs:/{run_id}/adapter",
            run_id=run_id,
            tags={"release_sha256": release},
        )
    if champion:
        pointer = json.loads((root / "champion.json").read_bytes())
        if pointer["release"] != release:
            raise ValueError("release is no longer champion")
        client.set_registered_model_alias(MODEL_NAME, "champion", version.version)
    return {"model": MODEL_NAME, "version": str(version.version), "release": release}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument(
        "--uri", default=os.environ.get("CSANGO_MLFLOW_URI", "http://127.0.0.1:5000")
    )
    args = parser.parse_args()
    pointer = json.loads((args.root / "champion.json").read_bytes())
    print(json.dumps(sync(args.root, pointer["release"], args.uri, champion=True)))


if __name__ == "__main__":
    main()
