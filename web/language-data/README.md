# Historical vocabulary explorer

The static research view models a **hypothetical cutoff**, not measured Northern
Csángó composition. The public inventory is the self authored C04 concept seed
(218 senses), plus only an explicitly approved public release if one exists.
Missing evidence is not evidence of absence. The separate synthetic demo uses
invented dates and mappings solely to exercise the interface.

## Build and check

From the repository root:

```sh
python web/language-data/build_test.py
node --test web/language-data/dashboard.test.mjs
python web/language-data/build.py artifacts/language-data-preview
python -m http.server 8000 --bind 127.0.0.1 --directory artifacts/language-data-preview
```

Open http://127.0.0.1:8000. The existing language-data-pages workflow builds
`lab/lexicon/` into the unified Pages console. No runtime service is required.

## Local research

Use only data authorized for local research. Prepare the normalized JSON
described below with `research_approval` in place of `release_approval` and
`research_ref` in place of each source's `redistribution_ref`. Obtain the
expected SHA-256 from the authorized input, then run:

```sh
python web/language-data/serve_private.py path/to/research.json --sha256 HASH
```

Open http://127.0.0.1:8765. The server binds to loopback and writes only to
ignored `artifacts/language-data-local/`. Stop it with Ctrl+C. Do not copy
that output into a Pages build. The public builder never reads local artifacts.

## Contract for C01/C02 and C05

The release envelope has `schema_version: 1`, `release_approval`,
`inventory_scope`, `sources`, `inventory`, `etymology`, `attested`,
`synthetic`, and optional `romanian` arrays. Sources contain `id, name, url,
attribution, license, redistribution_ref`; URLs must use HTTPS. Public
approval must cover the exact records and aggregates. The builder checks
structure and checksum, not the truth of rights assertions.

Inventory rows contain `id, lemma, sense, pos, source_id` and optional
`domain`. Reuse C04 IDs only for reviewed equivalent senses. Distinguish
homonyms and senses with separate IDs. Each evidence row has `entry_id,
source_id, locator, review_ref` and joins by ID, never by spelling.

* C01/C02: `etymology` rows additionally contain `date_type` (attestation
  or estimate), `scope` (headword or sense), `lower, upper, qualifier, origin`
  and optional `confidence` (high, medium, low, unknown). Exact dates have
  equal bounds; ranges and approximations have ordered bounds; before has
  null lower, after has null upper. Preserve source qualifiers and scope.
  Missing confidence or a headword only date cannot resolve a sense.
* C05: `romanian` rows additionally contain `form, confidence, evidence`
  (documented or synthetic). Preserve alternatives as separate rows. Only
  documented high or medium confidence equivalents qualify for the scenario;
  low confidence and synthetic candidates remain visible without substitution.
* B06: `attested` rows additionally contain `form, settlement, dialect,
  semantic_review`; dialect must be Northern Csángó and semantic review
  accepted. Only independently cleared records belong in the public release.
* C07/C08: `synthetic` rows additionally contain `form, romanian, method,
  status`; method is romanian_derived and status proposed or screened.
  These proposals never become documented Csángó or qualified equivalents.

An explicit steward approval and matching raw SHA-256 sidecar are required
for `public-release.json` and `public-release.sha256`. Do not commit private
research or unapproved generated outputs. No acquisition or coverage is implied
by the fixture or by the contract.

## Scenario rules

A sense definitely dated by the cutoff is retained. A sense definitely later
than the cutoff is substituted only if a qualifying Romanian equivalent exists;
otherwise it has no qualifying equivalent. Crossing ranges, approximate dates,
low or unknown confidence and missing sense dates remain uncertain. Before
and after bounds are exclusive. The earliest sense attestation is preferred
to estimates; multiple intervals retain uncertainty. Documented Csángó
mappings are shown independently. Shares use retained plus substituted senses
as their denominator; resolved coverage uses all filtered senses. Counts
include separate senses, not tokens or speakers. The historical chart and
statistics use the same filters as the bank, except classification, which
filters bank rows only.

## C02 grouped JSONL handoff

For authorized private data use:

```sh
python web/language-data/serve_private.py path/to/c02.jsonl --c02 --sha256 HASH --research-ref AUTHORIZATION
```

The adapter accepts groups with `language: "hu", headword, records`. Each
record needs a source-specific `id`, `homonym` (null if unknown), `source`,
`headword_date` and `senses`. Each sense needs its own `id` and may have
`gloss` (or `sense`), `date` or `sense_date`. Minimal projections without
glosses display the source sense ID and an explicit meaning-unavailable label.
The source needs `sha256, license` and `locator` or an entry `url`; it may
include `name, url, snapshot_url, attribution`. A sense may override the
source. Date objects use `status, year, year_min, year_max, qualifier,
confidence`. Bounds are inclusive anchors. ÚESz qualifiers `e.`, `u.` and
`k.` are supported. Missing date confidence stays unknown, even when the
record has a confidence label. Quarantined records and senses are excluded
and counted. Headword dates are displayed as context only.

The adapter uses the source hash, record ID, homonym and sense ID for stable
identity. The local grouped Kaikki projection contains sense IDs, POS and
dates without glosses. Its entry URL serves as the locator and its snapshot
URL identifies the source.

The local C05 reviewed projection uses `id, entry_id, lemma, sense, homonym,
status, selected_ro, selection_evidence, input_hash, review_ref`. Candidate
evidence includes `ro, method, confidence, locator` and may include source
and sense IDs. C05 concept IDs and C02 lexical IDs have different namespaces.
No automatic spelling join is performed. A reviewed crosswalk must identify
the exact C02 sense and C05 row, preserve alternatives and source locators,
and supply an explicit review reference and confidence before a documented
equivalent can qualify. A C05 `documented` status or `source` confidence
alone does not establish a high/medium reviewed sense match. Inferred and
ambiguous candidates remain unqualified. The inspected local C05 projection
has no populated review references. This adapter does not certify C01's 95%
independent precision/recall gate or authorize publication.

## Browser check

With a local server running, run
`node web/language-data/browser-check.mjs http://127.0.0.1:8000/`.
Set `CHROME_PATH` to a Chrome executable if it is not in the default Windows
location. The same check accepts the deployed explorer URL.
