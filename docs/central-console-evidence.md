# Central console evidence

## GPU smoke run

The private Kaggle notebook completed on a Tesla T4 with two sequential adapters. It used eight self-authored Hungarian training paraphrases and two synthetic validation paraphrases. These are infrastructure measurements and provide no evidence of Csángó translation quality.

| Base model | Training and evaluation time | Peak allocated GPU memory | Synthetic character similarity |
|---|---:|---:|---:|
| Qwen3-1.7B | 49.45 s | 2,662,173,184 bytes | 0.2232 |
| Qwen3-4B-Instruct-2507 | 51.50 s | 5,276,694,016 bytes | 0.6321 |

Model loading and dependency installation are outside the reported per-model times. Adapters and full logs remain outside the repository. No paid compute was used.

## Local data readiness

The existing paired V1 snapshot reports 271 training pairs and zero validation pairs. It has no paired test split. Its frozen source allocation contains 608 training, 50 validation and 109 test records. Those allocation counts describe source records and do not establish paired labels. The frozen quarantine excludes 11 IDs. No held-out payload was opened for this check.

The console release gate requires reviewed, non-excluded pairs in all three frozen splits and a matching quarantine checksum. The current snapshot is not an official release created by this gate. Real selection and promotion remain blocked until paired validation exists and a local champion is bootstrapped.

## Verification

The HTTP integration test creates a synthetic release through the loopback API, checks frozen allocation and rejects a cross-origin write. Targeted tests cover release validation, model defaults and the existing continuous pipeline fixtures. See the integration PR and exact-head CI for final verification.

See [the operator guide](central-console.md) for local setup, registry storage, selection and serving.
