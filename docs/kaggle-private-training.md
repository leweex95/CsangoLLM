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

Automatic requests require paired validation. The notebook reports chrF++ when
validation exists. These diagnostic versions have no champion alias and cannot
automatically enter serving. The local GPU pipeline retains its separate
paired-selection and promotion gates. The Kaggle diagnostic backend still needs
integration with those gates before it can promote a candidate.

The current snapshot has 271 training pairs and no paired validation or test
records. The completed one-off Kaggle run was explicitly diagnostic. The
automatic backend is therefore blocked until a suitable validation snapshot
exists. Training pairs use model-proposed Hungarian inputs and sourced Csángó
outputs.

The local runner uses a lock to avoid concurrent Kaggle submissions. If a host
crash leaves a lock, verify the Kaggle notebook has stopped before removing the
stale lock under the private operations directory. Private job files and
credentials must remain outside the repository.
