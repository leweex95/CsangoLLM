"""Register private Kaggle diagnostics locally without promoting a champion."""

import argparse
import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

MODEL = "CsangoLLM-translation-diagnostic"
URI = "http://127.0.0.1:5000"


def inventory(adapter: Path) -> str:
    if (
        not (adapter / "adapter_config.json").is_file()
        or not (adapter / "adapter_model.safetensors").is_file()
    ):
        raise ValueError("incomplete adapter")
    digest = hashlib.sha256()
    for path in sorted(p for p in adapter.rglob("*") if p.is_file()):
        digest.update(path.relative_to(adapter).as_posix().encode())
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def register(directory: Path) -> list[dict]:
    private = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM/private-data").resolve()
    directory = directory.resolve()
    if not directory.is_relative_to(private):
        raise ValueError("diagnostics must remain in private storage")
    from mlflow import MlflowClient  # pyright: ignore[reportMissingImports]

    client = MlflowClient(tracking_uri=URI, registry_uri=URI)
    try:
        client.get_registered_model(MODEL)
    except Exception as exc:
        if getattr(exc, "error_code", None) != "RESOURCE_DOES_NOT_EXIST":
            raise
        client.create_registered_model(MODEL)
    result = []
    for report_path in sorted(directory.rglob("report.json")):
        report = json.loads(report_path.read_bytes())
        if (
            report.get("kind") != "private_paired_diagnostic"
            or report.get("promotable") is not False
        ):
            raise ValueError("expected a non-promotable diagnostic")
        adapter = report_path.parent / "adapter"
        identity = inventory(adapter)
        versions = client.search_model_versions(f"name = '{MODEL}'")
        version = next((v for v in versions if v.tags.get("adapter_sha256") == identity), None)
        if version is None:
            tags = {
                "adapter_sha256": identity,
                "status": "diagnostic_unvalidated",
                "base_model": report["model"],
                "base_revision": report["revision"],
                "train_count": str(report["train_count"]),
                "validation_count": str(report["validation_count"]),
            }
            run = client.create_run(
                "0", tags={"mlflow.runName": "Kaggle diagnostic " + identity[:12], **tags}
            )
            run_id = run.info.run_id
            try:
                client.log_param(run_id, "base_model", report["model"])
                client.log_metric(run_id, "mean_train_loss", report["mean_train_loss"])
                client.log_artifacts(run_id, str(adapter), artifact_path="adapter")
                client.log_artifact(run_id, str(report_path))
                client.set_terminated(run_id, status="FINISHED")
            except Exception:
                client.set_terminated(run_id, status="FAILED")
                raise
            source = client.get_run(run_id).info.artifact_uri.rstrip("/") + "/adapter"
            version = client.create_model_version(MODEL, source, run_id=run_id, tags=tags)
        result.append(
            {"model": report["model"], "version": str(version.version), "sha256": identity}
        )
    if not result:
        raise ValueError("no diagnostic reports found")
    return result


def listing() -> list[dict]:
    query = urllib.parse.urlencode({"filter": f"name = '{MODEL}'"})
    with urllib.request.urlopen(
        URI + "/api/2.0/mlflow/model-versions/search?" + query, timeout=2
    ) as response:
        data = json.load(response)
    result = []
    for version in data.get("model_versions", []):
        tags = {tag["key"]: tag["value"] for tag in version.get("tags", [])}
        result.append(
            {
                "version": version["version"],
                "model": tags.get("base_model", "unknown"),
                "status": "diagnostic_unvalidated",
            }
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(register(args.directory)))


if __name__ == "__main__":
    main()
