# Validation extension research

Status is partial. No new independently reviewed, evaluation-permitted
sentence groups were established. The acquisition receipt records source
leads and the actual scope of the checks. The private lexical review is
not an evaluation release.

## Local audit

Run `python -m unittest discover -s tools/validation_extension -v`.
The audit accepts candidate JSONL, a nonsealed fingerprint inventory, and
its custodian receipt. Run

```sh
python tools/validation_extension/audit_extension.py --candidates candidates.jsonl --baseline nonsealed.jsonl --receipt receipt.json --output new-extension
```

The inventory must cover frozen train, validation and quarantine. Its
rows contain id, canonical connected group_id, source_id, fingerprints
and optional shingles. Fingerprints use the module's NFC/casefold/space
normalization and SHA-256. Shingles use hashed consecutive three-token
runs. The receipt has kind nonsealed_fingerprint_inventory, complete true,
covered containing train, validation and quarantine, and sha256 of the
inventory bytes. The custodian must verify completeness and group lineage.
No test payload is needed or accepted by the intended workflow.

Candidate rows require id, group_id, source_id, hu, cs_text, fingerprints,
unit sentence, translation_review independently_reviewed,
evaluation_permission allowed, permission_evidence and independence_evidence.
Evidence must be checked by the custodian before running. The script
checks declared evidence presence, not the truth of the declarations.
It rejects exact matches, shared three-token runs, overlapping baseline
groups and sources, and duplicate candidate records. Short paraphrases
and cross-language semantic duplicates still require human review.
Use a fresh output directory. Original files are never modified.

This is a screening tool. It does not authorize promotion, alter frozen
partitions or provide a sealed-test collision audit. A custodian must
verify any required sealed collision checks without exposing test text.
The real frozen inventory was unavailable during this work, so only
synthetic audit tests and a local lexical self-check were run.
