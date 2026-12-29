# QLoRA training

The CLI consumes separate A02 train and validation manifests. Each file path in a
manifest must be relative to the manifest directory and contain the corresponding
split directory. File bytes, counts, schemas, accepted quality status and split
labels are checked. Synthetic inputs require train lineage pointing to authentic
train IDs. Train/validation group, ID and exact target overlap is rejected.
The split steward remains responsible for near-duplicate and sealed test audits.
Never supply a test manifest or copy held-out references into training inputs.

The steward supplies a private rights JSON file. Its format is shown below;
values must come from actual documented decisions. The model gate remains
unresolved until E01's Hungarian quality criteria have been met or the owner
has explicitly approved a documented selection decision.

    {
      "train": {"allowed": true, "evidence": "receipt reference",
                "manifest_sha256": "<train manifest SHA-256>"},
      "validation": {"allowed": true, "evidence": "receipt reference",
                     "manifest_sha256": "<validation manifest SHA-256>"},
      "model_gate": {"allowed": true, "evidence": "E01 decision reference",
                     "revision": "cdbee75f17c01a7cc42f958dc650907174af0554"}
    }

Mixed runs also require a synthetic manifest and a `synthetic` rights entry
with the same fields as `train`. This interface records approvals and does not
grant rights. Keep receipts, inputs, checkpoints and outputs in private storage.

From the repository root, set PYTHONPATH to the repository and its `src`
directory, or install the project in editable mode. Run:

    python -m csango_llm.training.qlora --train <train.json> --train-sha <sha256> --validation <validation.json> --validation-sha <sha256> --rights <rights.json> --output <new-private-run-directory> --run-id <id> --dry-run

Remove `--dry-run` only after the model gate, rights and free GPU availability
have been checked. The Kaggle notebook provides the same commands and pins
Transformers 4.57.3, PEFT 0.18.0, Accelerate 1.10.1 and bitsandbytes 0.48.1.
Use a private notebook and approved private inputs. The Kaggle PyTorch/CUDA
combination must support bitsandbytes. Internet access to the pinned official
base and tokenizer is required if they are not cached. Check available quota
before running. E07 owns the first real GPU smoke test.

Default settings are rank 16, alpha 32, dropout 0.05, learning rate 1e-4,
batch size 1, accumulation 8, sequence limit 768 and seed 42. The chat
template must expose a stable assistant prefix. Only the assistant suffix
receives loss. Overlength records fail explicitly so the steward can review
them. Use `--synthetic <manifest> --synthetic-sha <sha256>
--synthetic-fraction <fraction>` for mixed training. The fraction is the
desired synthetic share, sampled deterministically with replacement.

The output includes configuration, checkpoints, adapter, model run record and
runtime hashes. Resume with identical arguments and
`--resume <output>/checkpoints/checkpoint-<step>`. Keep the entire private
run directory when restoring. Runtime reports allocated peak CUDA memory and
elapsed time, which can differ from GPU quota accounting. The notebook does
not upload or publish artifacts.
