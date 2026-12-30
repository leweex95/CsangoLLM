# Language data monitoring · public dashboard

A static GitHub Pages lexical explorer. The initial public snapshot intentionally
contains the **218 self-authored C04 Hungarian concept senses**; it is not the
entire Hungarian lexicon. No public etymology or validated Northern Csángó
mappings are presently available. Unknown means "not in this released
snapshot", not absent from the dialect. The source-readiness panel includes
receipt-level, historical statuses as of December 30, 2026, not per-term evidence.

## Build and preview

From the repository root:

```sh
python web/language-data/build_test.py
node --test web/language-data/dashboard.test.mjs
python web/language-data/build.py dist/language-data
python -m http.server 8000 --directory dist/language-data
```

Open http://localhost:8000. No external dependencies, APIs, raw corpus access,
or paid resources are required. The Pages workflow builds only these static files.

## Publication boundary and future ingestion

1. C01/C02: pass the independent ÚESz field-accuracy gate and verify
   redistribution rights for the exact structured data. Capture headword vs
   sense dates, qualifier, origin, source and review reference. The reported
   25,995 ÚESz words are not the entirety of Hungarian vocabulary and are not an
   acquired dataset. Keep unknown dates unknown.
2. B06: use reviewed Northern Csángó lexical alignments and separately verify
   distribution rights, split safety, dialect identity and semantic equivalence.
   A surface match or shared spelling alone does not establish a sense match.
3. C05/C07/C08: join checked Romanian equivalents to modern concepts using
   stable sense IDs and retain a specific source attribution and provenance.
   Proposed and screened forms are hypotheses, never attested forms.
4. A steward explicitly approves a public release (G01 data release, not merely
   local research/store/training rights). Normalize approved records to the
   below contract. Preserve upstream IDs, and map each reviewed relation to an
   explicit inventory sense ID. Do not copy raw concordances or speakers.
5. Commit reviewed `public-release.json` and corresponding
   `public-release.sha256` here in a separate approved data-release PR. The
   builder reads only these explicit tracked files, not private artifact paths.
   The checksum is a raw file SHA-256, with a single hexadecimal hash in the
   sidecar. Rights and review references must be independently verified by the
   steward; structural validation does not establish a license or approval.

### Normalized public release format (version 1)

The JSON object has exactly the following fields:

- `schema_version`: integer 1
- `release_approval`: nonempty verifiable approval reference
- `inventory_scope`: concrete dictionary edition / coverage description
- `sources`: array of unique objects with `id, name, url, attribution, license,
  redistribution_ref`; HTTPS URL and all strings nonempty.
- `inventory`: array of objects with `id, lemma, sense, pos, source_id`, optional
  `domain`. IDs unique; use distinct records for homonyms and senses.
  C04 IDs already exist and need not be included again.
- `etymology`: array of evidence records with
  `entry_id, source_id, locator, review_ref, date_type, scope, lower, upper,
  qualifier, origin`. Date type: `attestation` or `estimate`. Scope:
  `headword` or `sense`. Years are integer or null (open bounds). Qualifier:
  `exact`, `range`, `approximate`, `before`, `after`. Origin is string or null.
  Omit a date record entirely if no reviewed date exists. Multiple evidence
  records remain visible; only bounded, unambiguous sense-level attestation
  centuries count in the timeline.
- `attested`: array with `entry_id, source_id, locator, review_ref, form,
  settlement, dialect, semantic_review`. Dialect must be `Northern Csángó`;
  semantic_review must be `accepted`. One form per evidence item. Identical
  normalized forms from multiple settlements count as one variant.
- `synthetic`: array with `entry_id, source_id, locator, review_ref, form,
  romanian, method, status`. Method must be `romanian_derived`, status
  `proposed` or `screened`. Preserve original Romanian reference separately.

All evidence requires an existing entry and source ID. Matching is an explicit
sense-ID join; upstream B06/C06/C08 linguistically reviewed decisions are
required, not guessed string matches. Dates/mappings can coexist independently.
The dashboard totals count senses, with a distinct Hungarian spelling count
reported separately. Synthetic coverage never increases documented coverage.

The first deployment requires repository Settings → Pages → Source → GitHub
Actions. Thereafter the workflow runs on master pushes or manually. URL after
successful deployment: https://leweex95.github.io/CsangoLLM/ .
