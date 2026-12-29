# QLoRA training and open-base inference

The runner uses the provisional E01 Qwen3-4B-Instruct-2507 revision
`cdbee75f17c01a7cc42f958dc650907174af0554`. E01's Hungarian gate did not
pass. Checkpoint ID and immutable revision are configurable together. Review
license, task quality and data rights before a real run.

## Synthetic smoke

The self-contained [Kaggle notebook](../../notebooks/qlora_kaggle.ipynb) uses
four self-authored training pairs and two validation pairs. Target strings are
Hungarian placeholders labeled synthetic, with no claim of Csángó authenticity.
It installs pinned Python packages, loads public weights, trains for two steps
on CUDA device 0, evaluates, exports the adapter, loads the final checkpoint
into a fresh base and generates a response. It refuses non-T4 smoke hardware.
Kaggle may allocate two T4s. Only one is used.

Use an existing authorized Kaggle account with free GPU quota and Internet
enabled. Keep the notebook private and attach no datasets. Select GPU T4 ×2 or
push with Kaggle CLI 2.2.6 using `--accelerator NvidiaTeslaT4 --timeout 1800`.
Set private metadata and verify the owner and slug before pushing. The
notebook downloads the public base to an ephemeral cache and saves the small
adapter and checkpoints under `/kaggle/working/e05-smoke`. Do not publish
outputs. A saved notebook version preserves outputs subject to Kaggle limits.
Quotas and hardware availability depend on the account.

Regenerate the notebook after runner or schema changes with
`python -m csango_llm.training.build_notebook`. The test checks exact
notebook/runner/schema agreement.

## Local preparation and approved runs

Install the project in an environment with PyTorch, Transformers 4.57.3,
PEFT 0.18.0, Accelerate 1.12.0, bitsandbytes 0.49.1 and jsonschema 4.25.1.
Use a compatible CUDA PyTorch build for training. CPU-only development can run
the formatting tests without loading weights.

```powershell
python -m csango_llm.training.qlora --make-fixture artifacts/e05-fixture
python -m csango_llm.training.qlora --manifest artifacts/e05-fixture/manifest.json --schema contracts/sentence_pair.schema.json --output artifacts/e05-smoke --mode fixture --smoke
```

For approved runs, supply `--config config.json` with any Config fields and
select `--mode authentic` or `--mode mixed`. Set both `model_id` and
`revision` when changing the base. Defaults use rank 16, alpha 32, learning
rate 1e-4, sequence length 512, batch size 1 and accumulation 8. Choose a
`save_steps` that divides `max_steps`. Mixed mode samples synthetic training
rows without replacement to approximate `synthetic_fraction`. Validation
must be attested outside fixture mode.

The manifest has version 1, purpose `approved`, rights
`{"train":"allowed","validation":"allowed"}` and exactly two file entries
under `files`, named `train` and `validation`. Each entry contains a
relative `path` and SHA-256 `sha256`. Files contain A02 sentence-pair JSONL
records with matching split and accepted quality. Rights declarations must
be backed by approved evidence in each record's rights reference. Group
documents, speakers, sessions and duplicates upstream before splitting. The
runner additionally rejects cross-split IDs, document/speaker groups and
normalized exact text duplicates. No test split is accepted. Overlength
examples are counted and dropped without cutting targets. Only assistant
response tokens contribute to loss.

Checkpoints include optimizer and RNG state. Resume an interrupted run with
the same configuration and manifest, the same output directory, and
`--resume <output>/checkpoints/checkpoint-N`. Identity mismatches are rejected.
The exported `adapter/` contains PEFT weights and tokenizer files. The
report records hashes, versions, seed, diagnostics, finite losses, parameter
updates, checkpoint reload and GPU memory. Keep all run artifacts private and
outside Git. No corpus upload or model release is authorized by this guide.

## Open-base comparison

`OpenBaseProvider` in `evaluation/providers/open_base.py` uses the same
translation messages and greedy decoding as training. It accepts a pinned
`Config` and CPU float32 or CUDA NF4 runtime. It records latency and generated
token count. CPU float32 needs substantially more RAM than GGUF. Use the
same checkpoint, prompt and decoding policy for adapter comparisons. Frozen
E03 validation and E02 metrics are required for an actual E05 benchmark.
Final test data remains sealed for E10.
