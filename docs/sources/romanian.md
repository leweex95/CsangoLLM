# Romanian equivalents source review

## Selected method

The local cache records narrowly checked Hungarian Wikiszótár entries as Romanian
translation candidates. The page history identifies contributors and the page
footer specifies [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Retain the source link, attribution and license with each record. Review any
exceptional third-party content before reuse. Adaptations distributed under this
license require compatible share-alike terms. No bulk collection was performed.

The source is [Wikiszótár](https://hu.wiktionary.org/). Lookup evidence is
reference evidence for Romanian candidates only. It establishes no Northern
Csángó usage or historical borrowing. The source pages can change. Use page
history to pin revisions during a future approved release.

## Alternative access

[dexonline licensing](https://dexonline.ro/license) prohibits automated extraction
from the website without prior written consent, with an exception for officially
offered public datasets. Its eligible definition database uses ODbL 1.0, with
attribution and share-alike obligations. The page lists dictionaries excluded
from redistribution. The [official export protocol](https://wiki.dexonline.ro/wiki/Protocol_de_exportare_a_datelor_v5)
describes bulk XML synchronization and source identifiers. A future importer must
exclude restricted sources and review the exact export license and obligations.
No scraping, bulk download or export synchronization was run.

## Cache and output

The local cache is JSONL, one reviewed concept per line. Each record contains
`concept_id`, `lemma`, `sense`, `pos`, `ro`, optional `variants`,
`source_id`, `locator`, `license_url`, `attribution`, `method`, `confidence`,
`checked_on` and `review_note`. The current method permits only manually checked
Hungarian Wikiszótár links. Confidence remains low or medium pending sense review.
The cache is the lookup cache. The tool makes no network requests.

Run the module with a C04 inventory JSONL, the checked cache and a new output
directory. It writes `romanian_equivalents.jsonl` and `coverage.json`. Records
contain the C04 identity, sense, part of speech, domain, candidate or null,
variants and source metadata. Unknown records contain null source and form.
Reject stale concept identities and duplicate cache entries. Keep local outputs
in ignored artifacts or approved storage.
