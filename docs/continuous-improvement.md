# Continuous improvement

The private workflow connects versioned paired snapshots, drift detection, candidate training, shared validation, local promotion and stakeholder reporting. Frozen test data stays outside the loop. Public model distribution remains a separate owner decision.

## Local operation

Use a trusted Windows GPU host with the project's GPU dependencies and pinned models cached locally. Keep snapshots, run outputs and deployment storage under `%LOCALAPPDATA%/CsangoLLM/private-data`. Start the H05 supervisor and bootstrap an explicitly chosen GPU champion before enabling automatic selection.

Create a private JSON configuration with these fields.

```json
{
  "root": "<absolute private deployment root>",
  "protocol": {
    "prompt": "{source}",
    "decoding": {"max_new_tokens": 64, "do_sample": false}
  },
  "policy": {"minimum_gain": 1.0, "bootstrap": 1000, "seed": 42}
}
```

The policy values are starting settings to review before evaluating candidates. The GPU adapter applies its training system instruction to the formatted source. Validation uses paired weak references and grouped uncertainty intervals.

Run the watcher from a clean checkout at the approved master commit.

```powershell
python -m csango_llm.orchestration.watch --snapshots <private-snapshot-root> --runs <private-runs-root> --state <private-state-file> --approved-head <full-sha> --actor <github-login> --preset comparison --devices 0 --pipeline-config <private-config>
```

The runs directory must be inside the configured deployment root. The first poll establishes a baseline. Subsequent significant changes or an authorized manual workflow dispatch trigger training. Candidate evaluation runs sequentially on the first specified GPU. The supervisor receives a local activation request only when selection passes. A changed champion invalidates a stale promotion. Failed attempts are recorded in the private watcher state and require inspection before retry.

For a manual run use `python -m csango_llm.orchestration.pipeline --snapshot <snapshot> --output <new-run-directory> --root <deployment-root> --protocol <protocol-json> --policy <policy-json> --preset comparison --devices 0`. The output directory must be under the deployment root. Review the selection and stakeholder summary in the private run directory. The supervisor writes activation results under its requests directory.

## Acceptance

Run `python -m pytest tests/test_h07_continuous.py` for the synthetic end-to-end scenario. It covers a version change, drift, candidate planning, paired comparison, no-gain retention, activation failure, rollback and aggregate reporting. It substitutes fixture training and inference. Real GPU runtime, cost and model quality must be recorded separately when available.

The private v1.1.0 snapshot contains 42 weak validation pairs in one connected group. The [G02 audit](audits/g02-kaggle-diagnostics.md) reconciles the saved diagnostics. The matched 4B base remains unavailable and the grouped uncertainty interval cannot be estimated. The recorded decision retained the champion. Additional independently grouped references require rights and overlap checks before a versioned extension. No test split is opened for development. The dashboard's synthetic view is available at `web/monitoring/continuous.html?fixture=1`.
