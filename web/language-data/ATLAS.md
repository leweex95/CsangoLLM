# Lexical matcher

The matcher is part of the Vocabulary Explorer at `index.html#atlas`.
Choose a term group, inspect its sentence evidence, and drag a term or group
into the selected group. Use Add, Combine, Separate term, Set canonical,
Dismiss match and Undo for keyboard and touch workflows. Approved groups can be
exported as JSON together with the complete review board.

The Pages build uses the public vocabulary snapshot and keeps public edits in
the current browser session. Export and import a board to retain public draft
reviews. On the unified Pages site, open Connect private evidence and pair with
the local research console to load private sentences and save reviews locally.
The console uses its existing pairing token and origin checks. Private data is
served from the local computer and is excluded from the Pages build.

The private snapshot defaults to the MoMa research directory under
LOCALAPPDATA. A private console configuration may set `lexical_atlas_snapshot`
to another snapshot under the protected private-data root. The standalone
loopback server remains available for offline verification.

Suggestions combine shared meaning, contextual word overlap weighted by
rarity, and spelling similarity. The displayed rank is a sorting aid.
Context and spelling can suggest unrelated words, especially when translations
are absent. Review the full sentences before approving a group.

The public page has no corpus snapshot. The local server serves an authorized
private snapshot on loopback. Keep snapshots, review ledgers, exports and
screenshots in protected storage outside the repository and sync folders.

## MoMa research

With `src` on PYTHONPATH, run the following using the private MoMa root.

    python -m csango_llm.data.atlas_moma PRIVATE_ROOT --authorization RECEIPT --output PRIVATE_ROOT/lexical-atlas-research-v1.json
    python -m csango_llm.data.atlas_validate PRIVATE_ROOT/lexical-atlas-research-v1.json
    python web/language-data/serve_atlas.py PRIVATE_ROOT/lexical-atlas-research-v1.json

Open http://127.0.0.1:8766/index.html#atlas. The importer verifies the B06 training
view and B04 training candidate hashes. It reads separately collected
noncore documents from the original manifest and marks them as unpartitioned
research. It never reads validation or test files. The secondary material
requires grouping and a new authorization before any training use.

Surface groups use NFC and case folding. Similar spellings are suggestions
for review. They do not establish semantic or phonological equivalence.
Adjusted prevalence averages document coverage across observed villages.
The three-document support threshold is heuristic. Source and speaker groups
are provisional. Unverified translations and periods remain unavailable.

## Local review

Create a private JSONL ledger with action, group, reviewer, rationale and
reference on each line. Actions include approve and override with an attested
form, reject, merge with an other group, split with a new_group and observation
IDs, and annotate with sense, hu, ro and pos.

    python -m csango_llm.data.atlas_review SNAPSHOT LEDGER NEW_PRIVATE_OUTPUT

The output contains the revised atlas, decisions and approved normalization
mappings. Preserve the original snapshot and ledger for reversal. Training
and public redistribution require their own authorization.

## Validation

The validation command writes coverage and a deterministic sample beside the
snapshot. The sample includes village, frequency and spelling ambiguity strata.
Supply `--reference` with a JSON array of independently reviewed pairs
containing a, b and equivalent to calculate precision and recall on those
pairs. Empty strata and absent reference annotations remain unresolved.

    python -m pytest tests/test_lexical_atlas.py tests/test_atlas_review.py -q
    node --test web/language-data/atlas.test.mjs

With the local server running and Playwright and Chrome installed, run
`python web/language-data/check_atlas.py --url http://127.0.0.1:8766/index.html --local`.
Use an isolated `--review-file` for browser checks because they change the board.
