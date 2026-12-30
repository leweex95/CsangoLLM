# Private Kaggle training

The local console can request private Kaggle GPU diagnostics from the Training
tab. Select the backend and models, then start training. Qwen3-1.7B is always
included. The same selection is available in the **Request local training**
GitHub Actions workflow through its `backend` and `models` inputs.
Save automatic training settings in the console to use the selection when a
future drift decision triggers retraining.

The trusted local console consumes successful owner dispatches from the current
master revision. The host needs an authenticated Kaggle CLI and the local MLflow
environment. The Kaggle backend versions the private dataset, verifies its
mounted checksums, runs selected models sequentially on a free T4, downloads
outputs and registers diagnostic versions in local MLflow. The held-out test is
never staged or uploaded. GitHub receives the model selection only.

Automatic requests require paired validation. The default notebook mode remains
diagnostic. Opt-in selection emits private ordered validation predictions and
an unadapted Qwen17 baseline. The local bridge verifies staged data, candidate
inventories and the predeclared policy, then uses the existing paired bootstrap
comparison and release packaging gates. Only a selected candidate is queued
for local activation. The local champion still requires a successful serving
smoke test. Diagnostic MLflow versions have no champion alias.

The current snapshot has 271 training pairs and no paired validation or test
records. The completed one-off Kaggle run was explicitly diagnostic. The
automatic backend is therefore blocked until a suitable validation snapshot
exists. Training pairs use model-proposed Hungarian inputs and sourced Csángó
outputs.

The local runner uses a lock to avoid concurrent Kaggle submissions. If a host
crash leaves a lock, verify the Kaggle notebook has stopped before removing the
stale lock under the private operations directory. Private job files and
credentials must remain outside the repository.

## Opt-in local selection

Provide a private policy JSON with `minimum_gain`, `bootstrap` and `seed`
before launching. The fixed protocol uses the source directly, greedy decoding
and 128 new tokens. Selection compares paired validation predictions with
grouped bootstrap intervals. The sealed test is never staged or read.

    python -m csango_llm.orchestration.kaggle_runner --snapshot $snapshot --root $privateRoot --models qwen17,qwen4 --policy $policy

This command uses the existing private Kaggle submission workflow. Confirm
permission for that external processing before running it. For an existing
champion, supply `--champion-envelope $envelope` with predictions collected
locally using the same snapshot and protocol for the current champion.
Without that comparable envelope, the runner refuses selection. The envelope
must be produced by the trusted local evaluation pipeline.

The local bridge can also be run on an already downloaded, matching job:

    python -m csango_llm.selection.kaggle_promotion --snapshot $snapshot --job $job --root $privateRoot --policy $policy

Supply the same champion envelope if applicable. Jobs and receipts remain in
private storage. Repeated promotion of the same job requires a fresh job
directory because candidate outputs are immutable. Weak references limit the
interpretation of quality scores. No public model release is created.
