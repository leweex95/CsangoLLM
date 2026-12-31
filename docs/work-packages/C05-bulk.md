# C05 bulk Romanian acquisition

Status PARTIAL. The bulk resources are locally indexed. Full C01/C02 inventory
coverage awaits the gated inventory export. Romanian forms are translation
candidates only. They provide no evidence of authentic Csángó usage.

## Sources and rights

- [Hungarian Wikiszótár dump](https://dumps.wikimedia.org/huwiktionary/20261201/huwiktionary-20261201-pages-articles.xml.bz2)
  provides explicit translation tables. The importer accepts Hungarian headword
  templates and Romanian translation templates within translation blocks.
  Page revision links and table labels preserve evidence. Unlabelled tables
  require review. Unsupported template forms are skipped.
- [Kaikki Hungarian](https://kaikki.org/dictionary/Hungarian/) and
  [Romanian](https://kaikki.org/dictionary/Romanian/) provide English Wiktionary
  lexical senses in JSONL. Exact English gloss and POS equality retrieves
  inferred candidates. Polysemy, register and English gloss conventions can
  produce false matches. Inflection-only senses are excluded.
- [Wiktionary copyright](https://en.wiktionary.org/wiki/Wiktionary:Copyrights)
  and [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) permit
  reuse with attribution and applicable share-alike terms. Retain revision
  links, source hashes and transformation notices. Review exceptions and
  release obligations before redistribution. No data release is authorized.
- [WikDict](https://download.wikdict.com/dictionaries/sqlite/2_2026-11/)
  lists no hu-ro or ro-hu pair. Its [license description](https://www.wikdict.com/page/download)
  identifies Wiktionary/DBnary CC BY-SA. The
  [Apertium Hungarian](https://github.com/apertium/apertium-hun) and
  [Romanian](https://github.com/apertium/apertium-ron) packages are monolingual.
  No direct pair was verified, so neither is used as translation evidence.
- [Wikt2dict](https://hlt.bme.hu/en/resources/wikt2dict-dictionaries) lists
  bulk dictionaries, but the download host was unreachable during this run.
  No data was imported from it. Dexonline website extraction is prohibited
  without consent under its [terms](https://dexonline.ro/license).

## Reproduce locally

Use Python 3.11. Keep downloads, indexes, review links and outputs under ignored
artifacts/. Acquire the two Kaikki JSONL files with the acquire command and
download the dated Wikimedia dump from its official URL above. The Kaikki
URLs are rolling downloads, so retain the downloaded files and receipt hashes.

    python -m csango_llm.linguistics.modern.romanian_bulk acquire artifacts/c05
    python -m csango_llm.linguistics.modern.romanian_bulk index artifacts/c05/hu.jsonl artifacts/c05/ro.jsonl artifacts/c05/index.sqlite
    python -m csango_llm.linguistics.modern.romanian_wikiszotar artifacts/c05/index.sqlite artifacts/c05/huwiktionary.xml.bz2
    python -m csango_llm.linguistics.modern.romanian_bulk join artifacts/c05/index.sqlite artifacts/c05/bank.jsonl artifacts/c05/join.jsonl

The index command expects the named official sources. The dump importer
modifies the index transactionally and rejects a second import. Use a fresh
index for a new snapshot. The join accepts C01 records, grouped Hungarian
records with records arrays, and explicit lemma/sense/POS rows. Preserve
upstream identifiers and dates. No year cutoff is applied. C01 raw evidence
is not automatically interpreted as a gloss. Supply a JSONL review link with
id, wikt_sense_id or hu_sense_id, and review_ref to bind a specific sense.
Exact unique gloss or table-label matches with POS remain inferred.
Unreviewed headword matches are ambiguous. Missing matches remain missing.
Source translation evidence and inferred pivot evidence remain separate.
The receipt records input and output hashes and coverage. To reuse unchanged
units after inventory expansion, pass --previous with the previous output.
The receipt and index must match. Changed links or units are recomputed.

## Measured local run

Kaikki indexed 52,771 Hungarian senses across 39,271 spellings and 122,840
Romanian senses across 105,186 spellings. The Hungarian dump supplied 6,126
translation-template rows. Indexing took 104.5 s and dump import 181.75 s.
The C04 join took 99.172 s and produced 218 sense rows, 217 unique spellings,
83 spellings with candidates and 134 without. There were 84 ambiguous rows
and 134 missing rows under the then-current conservative join. Candidate
presence does not establish sense coverage. No full C01/C02 run occurred.
The dump SHA-256 was
fde63472dd1e01a455aa886c38596c139fdd066dce9b0a58a0c9aa1d4c47878d.
No GPU or paid API was used.

## Sample review

A seed-42 sample of distinct Wikiszótár headwords was manually screened for
plausibility. Examples included ház-independent entries for patak/pârâu,
szenvedés/suferință, árbóc/catarg, azurit/azurit, and zsoké/jocheu.
These appear plausible in their ordinary senses. határ/limită needs context
for border versus abstract limit, and úszás/natație may be too narrow for
the activity of swimming. This screening does not establish accuracy across
the bank. Independent bilingual review and historical sense alignment remain
pending. Keep candidates local and do not promote them to attestation.

## Handoff

Branch wp/c05-bulk-romanian. Dependencies C01/C02 inventory and C04 concepts.
Next ready work is incremental joining when C02 releases a gated export.
Dashboard consumers should display candidate status, provenance and dates
separately. Shared schema changes require coordinator review.
