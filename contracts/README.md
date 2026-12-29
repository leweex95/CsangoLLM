# Contract v1 (1.0.0)

The JSON files in `contracts/` are JSON Schema 2020-12 contracts. Run the dependency-free validator with `from contracts.validate import check`; it returns a list of path-qualified errors. It implements the subset used here and additionally requires NFC strings. Normalize copies at ingestion, retaining the original raw text separately. NFC preserves phonetic distinctions. Null means unknown; empty arrays mean no entries recorded. IDs must be stable within the producer's namespace.

## Producers and consumers

| Contract | Producer | Consumer |
|---|---|---|
| source_registry | acquisition/rights review | all ingestion and release gates |
| raw_transcript, raw_lexicon | source adapters | cleaning and linguistic review |
| split_assignment | grouping and splitting | training and evaluation |
| sentence_pair | alignment | retrieval, training, evaluation |
| attested_lexicon, etymology | linguistic review | retrieval and terminology review |
| modern_lexicon | terminology proposals | augmentation and review |
| synthetic_pair | augmentation | training and evaluation |
| benchmark_manifest, model_run | dataset release and training | evaluation and reproducibility |
| evaluation_record, evaluation_summary | evaluator | reporting |
| translate_request, translate_response, health, error | API | web client |

## Semantics

Rights actions are independent. Unknown and blocked are both ineligible for the action. An allowed action requires documented evidence and date before operational use. External processing includes sending text to a third party. Schema validity does not establish rights or consent.

Transcript segment offsets are zero-based Unicode code-point offsets into raw text, with exclusive end. Preserve annotations and exclude interviewer and Romanian-only material from primary pairs. Keep raw and normalized text distinct. Group documents, speakers and cross-source duplicates before splitting. A split assignment group must represent the connected group of all such links. Never use held-out material in training, lexicons or prompts. Check source and parent IDs against the relevant release before use.

Sentence origins distinguish attested, proposed, synthetic and unknown. Generated pairs must be marked synthetic and use the synthetic contract with parent and recipe metadata. Proposed terms are hypotheses. Settlement and dialect require evidence. Etymology bounds describe evidence or estimates and do not establish historical presence. Dates use source-qualified ISO year or date strings where known.

Use `artifacts/<dataset_version>/<split>/<contract>.jsonl` for private or approved data and `artifacts/<dataset_version>/manifest.json` for the manifest. Paths in the manifest are relative to the version directory. SHA-256 covers exact file bytes; counts are JSONL records. Store artifacts outside Git. Verify checksums and group isolation before consumption. Manifest validation alone does not verify files.

## HTTP

POST /translate accepts translate_request with text and nullable model. Return translate_response on success and error on failure. GET /health returns health. No source text logging by default. Metrics include their denominators; report limitations and latency in milliseconds. Use validation for selection and reserve the test split for predeclared evaluation.

## Compatibility

Version 1 rejects unknown fields. Coordinate changes with producers and consumers through A01/A02. Breaking changes require a new major version and new schema IDs. Even additive required fields need coordinated rollout. Pin the schema checksum in release manifests. Fixtures are deliberately artificial MOCK_ONLY placeholders and must never enter genuine releases.

## Schema checksum

The bundle checksum is SHA-256 of concatenated UTF-8 lines `filename:sha256hex\n`, sorted by filename, for all `*.schema.json`. See receipt for the v1 value.

