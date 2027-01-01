# C01/C02 historical word bank

Status PARTIAL. The private bank currently contains Kaikki lexical records.
ÚESz full extraction remains gated. The eight-field comprehensive gate in
`uesz.py` and `uesz_audit.py` is unchanged.

## Access and source inventory

The [official download index](https://uesz.nytud.hu/downloads.html) lists 33
dictionary PDFs and nine supporting PDFs, including the word index and usage
guide. The [institutional announcement](https://nytud.hu/esemeny/az-uj-magyar-etimologiai-szotar-bemutatoja)
confirms an XML database. The [search help](https://uesz.nytud.hu/advancedhelp.html)
describes the searchable fields. No public XML export or bulk API contract was
identified. The legal notice requires prior written permission for copying and
processing-system storage. The existing receipt reports owner-confirmed research
approval for the local H pilot, with the written scope unavailable. It does not
establish permission for all volumes, training, external processing or release.
No undocumented endpoints were queried. Seek written scope and XML delivery
through the institutional contact recorded in `uesz.md`.

The [Kaikki Hungarian download](https://kaikki.org/dictionary/Hungarian/index.html)
and [raw data guidance](https://kaikki.org/dictionary/rawdata.html) describe
Wiktextract snapshots. The local postprocessed JSONL was downloaded directly.
[Wiktionary terms](https://en.wiktionary.org/wiki/Wiktionary:Copyrights) require
attribution and applicable share-alike terms. The adapter retains page and
history links, snapshot hash and license. Third-party quotations are excluded
from the projection. Review rights before release or training.

The [MEK catalog](https://mek.oszk.hu/07000/07026/index.phtml) provides scans of
Szarvas and Simonyi's 1890–1893 historical dictionary. All three original
volumes were downloaded for private research. Their text layers contain OCR
errors and column interleaving. They were not merged into the bank. The separate
[dHUpla edition](https://dhupla.hu/text/Magyar_Nyelvt%C3%B6rt%C3%A9neti_Sz%C3%B3t%C3%A1r)
is marked in copyright and was not extracted. Original scans have 878, 832 and
968 pages respectively. SHA-256 values are
`aa5a2e948b8a103110fc6c06fe8cf2ec0ec28c533568b989457fd6dc101764c0`,
`9a51429c5df6af230cce7b4f3e59ad7dad35fd7b31b74f27c85c8fa74db2439a`
and `67c25aff33b10963cc2b016173282d3b4144853486c385b4ff775fe931111029`.
Citation codes in these volumes do not automatically establish first dates.

## Measured local results

The Kaikki snapshot SHA-256 is
`27dc483058ac0e95a37d4bcaee670150f9a1057679b2c02891b1c2ebad38847b`.
The 78,895 input rows yielded 74,988 lexical records, 72,929 spelling groups
and 90,796 senses. The adapter merged 3,907 repeated lexical rows. Structured
origin labels were found on 8,295 records. There were 888 unverified prose
date hints, all quarantined. No dates are accepted as documented or estimated
in the grouped bank yet. These counts include inflections and proper names and
are not coverage of the ÚESz inventory. Overlap with its reported 25,995 words
has not been measured. Kaikki processing took 69.95 seconds and grouping took
23.75 seconds on the local CPU. The grouped file hash is
`fda0865b7560faa3bec57315e1f81e14352eff8caad7faad85ef90d49eceed8c`.

The existing H PDF yielded a diagnostic minimal-profile sample of 44 records,
69 senses, eight proposed dated records and 28 quarantined records in 9.968
seconds. This is output presence, not accuracy. Independent headword and date
precision and recall are unmeasured. The sample is excluded from the bank.
The reported eight-field v6 audit failed, and v7 has no passing fresh gate.
No GPU, paid API, training or external processing was used.

## Schema and operation

Private JSONL groups NFC spellings into `records[]`. Each lexical record has
an ID, headword, homonym, source locator and hash, origin, confidence,
quarantine reasons, headword date and independently scoped sense dates.
Dates use documented, estimated or unknown status with nullable year bounds
and the source qualifier. Bounds are inclusive anchors. Before/after anchors
remain open on the opposite side and circa has no invented interval. A spelling
group does not assert that records from different sources are the same lexeme.
Kaikki homonym identifiers and ÚESz homonym numbers are source-specific.

Run the Kaikki adapter and merger with `PYTHONPATH=src` and new output paths
under ignored `artifacts/`. The source JSONL must be obtained locally and its
snapshot provenance retained.

For ÚESz, use `python -m csango_llm.data.uesz_wordbank_run` with a PDF,
`--source`, `--rights` and `--work`. The rights file must bind the PDF hash
to a permission reference and explicit local storage, extraction and research
grants. Audit preparation uses `--audit-pages` and a seed. Use
`--holdout-after` with prior exposure manifests to exclude previously
reviewed pages. Independently annotate every entry on selected pages, including
missing headings and dates. Gold JSON contains `manifest_sha256`,
`reviewed_pages`, `independent_review`, `exhaustive_pages` and `rows`.
Rows contain page, headword, homonym and date. Score with
`python -m csango_llm.data.uesz_wordbank_audit MANIFEST PREDICTIONS GOLD
--output REPORT`. The scorer verifies the runner's combined pipeline hash.
Full mode requires a passing hash-bound report with at least 95% precision and
recall for both fields. Missing metrics fail. No reviewed gold exists yet.

Keep all source PDFs, annotations, checkpoints and outputs in ignored local
artifacts. Coordinate schema changes with C05 and the language monitoring
worker. The schema handoff was sent to both. C03/C07 may use permitted
infrastructure after their own gates. Full ÚESz scaling needs verified
volume-specific rights and independent audit results.

## C02 audit recovery

The v8 parser and the minimal runner were incompatible because the runner
still required v7. The runner now checks v8, binds predictions to the audit
manifest and requires at least 50 distinct reviewed entries. This repair
does not certify extraction accuracy. The separate comprehensive gate remains
unchanged. No private source PDF, prior exposure manifest or grouped inventory
was present in the checkout used for this repair. A fresh visual audit and
coverage measurement therefore remain outstanding.

## Additional structured source review

The [TMK deposit](https://hdl.handle.net/21.15109/ARP/KPFUAG) lists
CC BY-NC 4.0 and contains Old and Middle Hungarian informal texts with
morphological annotation. The [project](https://tmk.nytud.hu/) describes
private letters and court records before 1772. This is potential occurrence
evidence, not a dictionary of first attestations or etymologies. Review
document dating and lemma normalization before joining. Noncommercial use
and attribution conditions require review for downstream use. The deposit
presented an access challenge in this environment, so no data was acquired.

The [historical corpus catalog](https://metashare.nytud.hu/repository/browse/hhc-hungarian-historical-corpus/4afd693e6ba711e2aa7c68b599c26a0651325e2993be4cc2a4950546705978a0/)
lists restricted academic noncommercial use and no derivatives. It is
unsuitable for an unapproved derived bank. Neither corpus establishes
Northern Csángó usage. No additional ÚESz volumes were downloaded.
