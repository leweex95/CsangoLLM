# Central research console

The shared console brings annotation, data, models, training, evaluation, releases and translation into one navigation surface. The public Pages site serves static assets. Private operations run on the Windows loopback console and never send corpus contents to Pages.

## Local setup

Install the tracking server with `powershell -File deploy/setup-mlflow.ps1`. The current user's logon task starts MLflow on `127.0.0.1:5000`. Its SQLite database and artifacts live under `%LOCALAPPDATA%/CsangoLLM/mlflow`. Logs are in the same directory. Check `/health` and the scheduled task state after startup.

Build and start the console with `deploy/start-console.ps1 -Studio <pages-checkout>`. The Pages checkout supplies the annotation studio. The private configuration is created once with `deploy/setup-console.ps1`, passing the snapshot directory, frozen assignment JSONL, quarantine receipt and Pages checkout. The optional `-AtLogon` switch installs a per-user Windows Startup shortcut. Supply `-Python` pointing to the project GPU environment when using a GPU host. The console listens on `127.0.0.1:18770`.

For an existing configuration, run `deploy/install-console-startup.ps1 -Studio <pages-checkout> -Config <private-config> -Python <python.exe>`. The shortcut launches the console hidden at user logon. A local checkout outside a synchronized folder is recommended for the runtime. Check the console endpoint and `%LOCALAPPDATA%/CsangoLLM/console-python.log` after logon.

The console reuses its built site until either checkout changes revision. Use `-Rebuild` after editing uncommitted sources. Startup output is recorded in `%LOCALAPPDATA%/CsangoLLM/console.log`.

The `-AtLogon` setup also installs the local serving supervisor. To add it to an existing configuration, run `deploy/setup-serving.ps1 -Python <project-python>`. The supervisor listens on port 18001 and reports a degraded health state until a champion is activated. Serving logs are kept in `%LOCALAPPDATA%/CsangoLLM/serving.log`.

The initial snapshot may contain training pairs alone. The console shows paired snapshot counts separately from the frozen source allocation and release receipts. An official local release requires reviewed, non-excluded pairs in every split, matching frozen assignments and the quarantine. Import a local annotation file in the Annotation tab, save edits, then create a new version. Release files remain in private storage. Existing legacy snapshots are not automatically declared official releases.

The public Data tab reads a dated aggregate snapshot from `web/console/public-status.json`. Update this file with approved aggregate evidence when publishing a new public dashboard revision. The local console reads live private metadata. The public site has no access to the private database.

## Training and selection

The mandatory default is `qwen17`; `qwen4` is optional. The Training tab and the GitHub Actions **Request local training** workflow accept the same allowlisted keys. GitHub Actions validates a request. The console consumes new successful dispatches from the configured `github_actor` and the checked-out, synchronized master SHA. Set the actor with `-GitHubActor <owner-login>` during setup. Existing dispatches are recorded on the first poll without replay. The console waits for paired validation before starting a request. Avoid running the separate H05 watcher against the same deployment root.

The local console checks new official releases every five minutes. It compares training data only, using added or changed pairs and distribution shifts. A significant change schedules one attempt when paired validation exists. Failed attempts require inspection and a manual retry. Cache the pinned models locally and install the GPU dependencies on the trusted host. The pipeline trains sequentially on one GPU by default.

Candidates and champion are evaluated on the same Hungarian-to-Csángó validation pairs. Selection uses mean sentence chrF++ improvement, a grouped paired bootstrap interval with lower bound above zero, and no increase in failed predictions. The configured minimum gain defaults to one chrF++ point. Weak labels and character overlap limit what the score establishes about meaning and dialect quality. Test payloads remain outside training and selection.

For the first run, the unadapted mandatory base model supplies the comparison baseline. The same selection criteria apply before any initial champion is activated. A failed comparison leaves the registry without a champion.

The local supervisor activates a selected adapter after a smoke check. The console mirrors the active version and its adapter to the local MLflow registry using the `champion` alias. Start the supervisor as described in [continuous improvement](continuous-improvement.md). The Translator tab calls the local inference service on port 18001 through the loopback console. Set `inference_port` to 18000 for the alternate local service. Public Pages cannot serve a private model without a separately authorized backend.

## GPU smoke baseline

The Kaggle notebook in `notebooks/kaggle_baseline.py` trains two pinned Qwen adapters using self-authored synthetic Hungarian examples. It exercises free GPU training and reports actual runtime and held-out synthetic scores. Its outputs are research infrastructure checks and cannot establish Csángó translation quality. Real paired-data GPU training requires an authorized execution environment and a populated paired validation split.
