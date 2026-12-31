# G02 Kaggle diagnostic reproducibility audit

**Status PARTIAL.** The saved private diagnostic receipts reconcile locally.
This is not E10 formal evaluation or release certification.

## Measured evidence

Both runs used the v1.1.0 weak research snapshot, with 271 training pairs and
42 validation pairs in one connected group. The uploaded train and validation
text and order match the frozen local snapshot. Snapshot, upload, source report,
training report and adapter inventories were checked against their recorded
hashes. Each adapter inventory contained ten verified files.

| Model | Pinned revision | Corpus chrF++ | Mean sentence chrF++ |
|---|---|---:|---:|
| Qwen3-1.7B | `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e` | 28.1254 | 30.0427 |
| Qwen3-4B-Instruct-2507 | `cdbee75f17c01a7cc42f958dc650907174af0554` | 25.3501 | 26.7297 |

Model names and revisions agree across the diagnostic reports and training
receipts; adapter configuration names agree with the reported bases. The
adapter configuration does not independently attest the base revision.
Base weight hashes from the Kaggle runs were unavailable.

SacreBLEU 2.5.1 with `CHRF(word_order=2)` reproduced both reported corpus
scores on all 42 predictions. H04 uses mean sentence chrF++ and reproduced
its saved score, latency, failure and slice comparisons. The 1.7B base mean
was 26.3570, giving a paired delta of +3.6858. The 4B delta of +0.3728
in the historical H04 receipt uses the 1.7B base and cannot isolate 4B
adaptation. Both candidates had zero failed predictions.

The saved protocol uses a source-only user message, a translation system
instruction, deterministic decoding and a 128-token cap. The local notebook
source contains the corresponding prompt, seed 42 and generation settings.
Its exact execution identity is not independently attested. The reconstructed
H04 policy matches the stored policy hash, with minimum gain 1.0, 1,000
bootstrap trials and seed 42.

With one group, grouped uncertainty intervals are unavailable. The recorded
decision and reconstructed decision both retain the champion. No promotion
was performed by this audit.

## Reproduce locally

Use authorized private paths and a new output file. Install SacreBLEU 2.5.1
in an isolated local environment to recompute corpus scores. Without it,
corpus verification is reported as unavailable.

~~~powershell
python -m csango_llm.evaluation.diagnostic_audit --snapshot <snapshot> --operation <operation> --notebook <notebook> --output <new-private-report>
~~~

The measured audit took 2.48 seconds on CPU. It made no GPU or API calls
and opened no sealed test payload. The report contains aggregates and hashes
only. Keep real audit receipts in authorized private storage.

## Matched 4B local feasibility check

The existing 4B adapter and its training receipt identify
`Qwen/Qwen3-4B-Instruct-2507` at revision
`cdbee75f17c01a7cc42f958dc650907174af0554`. The workspace's
`artifacts/public-base` contains only the 1.7B base. An offline check of the
configured Hugging Face cache found no pinned 4B config, weight index or
single-file safetensors. The local adapter alone cannot produce an unadapted
baseline. No 4B inference was run.

The system Python has torch 2.9.1, Transformers 4.57.3, PEFT 0.18.0,
Accelerate 1.12.0 and huggingface-hub 0.35.3 installed. The workspace virtual
environment lacks the first four packages. The missing resource is the
authorized, complete pinned 4B base and tokenizer with verifiable weight
identity. A future matched run must use the system runtime or a separately
validated equivalent, the frozen validation rows only, and the saved prompt
and deterministic 128-token decoding protocol. Record hashes and runtime
versions before scoring. The one-group uncertainty gate still applies.

This check used local inventory only. No download, GPU job, training,
sealed-test access or promotion was performed. The matched 4B score remains
unavailable and G02 remains PARTIAL.

## Release blockers

* E10 formal evaluation and its authorized, predeclared one-time receipt
  remain unavailable.
* Independent validation groups and a matched unadapted 4B comparison
  are missing.
* References are weak owner-reviewed labels. They do not establish linguistic
  accuracy.
* Complete runtime and code provenance, base weight hashes, and independent
  release-rights and serving identity attestations remain required.
