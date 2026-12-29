# E03 benchmark protocol

Status: infrastructure verified with self-authored fixtures only. No real paired
benchmark is frozen. B08, evaluation rights and reference review are required.
The B07 source candidates are not translation gold. Do not infer native
acceptability from automatic scores or from the fixture's simulated labels.

## Freeze and custody

Use the reviewed B08 sentence-pair release in B07 format. Verify the assignment
and audit checksums, all source record hashes, evaluation rights and quality
review. Resolve cross-split duplicate review candidates before freezing. Supply
quarantined IDs (including descendants) to `freeze`; assignments containing
them are rejected. Preserve the existing group and split IDs. The custodian
supplies hashes and counts of the separate UTF-8 JSONL payloads, with original
records unchanged. Store them as `validation/records.jsonl` and
`test/records.jsonl`. Train data is never opened by the evaluator.

Freeze the manifest and record its SHA-256 independently in the release receipt.
The manifest includes IDs, group and village counts, source hashes and protocol,
but no sentence text. The supplied hash is a trust anchor, not a signature.
Keep real manifests and payloads in approved private storage. Put the test
directory under separate access controls: the phase argument is an accidental
access guard, not an authorization system. Only the E10 custodian may open it
after validation selection. The runner creates an exclusive receipt before
test access; preserve it even on failure and obtain owner review for any rerun.
Never put references into prompts, retrieval, training or UI.

## Comparisons and measures

Freeze the exact base checkpoint revision, source-only prompt, decoding settings,
seed, candidate names and sample IDs before training. Compare the unmodified
base with authentic-only where feasible and mixed adapters; include a GPT
baseline only if separately authorized. Record actual adapter paths or revisions
in the model configuration. Select settings on validation only. E10 evaluates
the selected model and the predeclared comparisons once. Document deviations
and missing candidates before opening test.

Primary effect: paired corpus chrF++ difference from base. Character orders
1–6, word orders 1–2, beta 2, effective orders, case sensitive; NFC and
whitespace normalization, Unicode word and punctuation tokens. TER uses
word edit distance with greedy matching block shifts (maximum block 10,
distance 50); it can differ from other TER implementations. Lower is better.
Exact match uses NFC and whitespace normalization. Lexical F1 uses multiset
token overlap. Report failures as empty outputs in automatic scores; retain
all examples in denominators. Report latency separately.

Local reviewers score semantic preservation 0 (lost), 1 (partial), or 2
(preserved), and assign omission, addition, meaning_change, lexical, grammar,
dialect_uncertain or format labels. Runtime failures receive a zero and a
failure category. Unreviewed outputs remain null. Review meaning and lexical
errors as a guardrail; report coverage and effect sizes rather than inventing
a threshold after observing results. No external judge is enabled.

Report per-village counts and group counts. Resample whole groups with
replacement for paired chrF++ intervals using the frozen seed. Intervals are
descriptive: few independent speakers/documents can make them unstable, and
village coverage may be absent. Aim for 100 authentic test pairs, but count
groups and disclose shortfalls. Normalization reliability requires independent
review of source alignment and dialect forms; a checksum proves identity only.

## Modern challenge

Separate exploratory prompts, authored for this project: “Lemerült a telefonom.”
“Az orvos időpontot adott.” “A diák elküldte a házi feladatot az interneten.”
“Késik a villamos.” No authoritative target is supplied. Review meaning,
terminology and uncertainty with the rubric above; label proposed terms and
synthetic outputs explicitly. Do not score against invented native gold or
combine these prompts with attested benchmark scores.

## Fixture execution

`python -m pytest tests/test_e03_benchmark.py -q` creates self-authored split
files and exercises freezing, sealing, paired models, failures and the CLI.
The CLI accepts a directory, manifest JSON, trusted hash, fixture JSON
(variant → prompt → response), and a new output file:

`python -m csango_llm.evaluation.benchmark_runner DIR MANIFEST SHA256 FIXTURE OUTPUT`

For local models call `evaluate` with a mapping of callable providers and
`ModelConfig` objects. Each provider receives only the formatted source prompt
and its configuration. Providers must enforce their own timeout and rights
policy. Supply a local reviewer to assess semantics. Reports omit source,
reference and prediction text; keep real reports in authorized storage.
