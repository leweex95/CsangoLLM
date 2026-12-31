# C01 — ÚESz access and permission

## Version 4 visual audit and decision

**PARTIAL — 95% gate failed.** Full extraction was not run. The accessible H PDF
is a pilot volume, not the entire dictionary. Raw PDFs, checkpoints, review cards,
judgments and extracted records remain in ignored local `artifacts/`.

The original 12 earliest-year disagreements were checked against the PDF.
The following are original v2 candidate ordinals, not dictionary identifiers.
Seven reference-only entries (846, 95, 271, 768, 259, 440, 666) were incorrectly
matched to the following entry by the comparison script. Three repeated-heading
cases (474, 696, 740) matched the wrong occurrence in the reference check.
One embedded subheading (481) mixed evidence across boundaries. One qualified
date annotation (246) was interpreted as an earlier attestation by the parser.
The first ten are reference-matcher defects, the last two expose boundary and
date-association problems. A qualified annotation cannot establish a date without
linguistic interpretation.

Version 4 requires entry markers after candidate headings, associates dates
with the start of attestation items, separates numbered senses, recognizes
qualified donor labels and spaced arrows, and quarantines ambiguous date
annotations. Raw evidence and tentative normalized classifications remain
separate. Cross-references, complex attestations and semantic development
still need work. Unreviewed records are not training-ready.

The repeated 30-entry PDF-text diagnostic found 14 agreements among 21
comparable entries; 9 could not be compared by its conservative matcher.
This is a diagnostic, not visual accuracy. The fresh sample used seed 903112,
page stratification and excluded earlier pilot and visual-review candidates.
All 50 review cards were checked against rendered PDF pages. Scoring uses
exact field-group agreement, including the complete attestation and sense
groups. A wrong nonempty group counts as both a false positive and a false
negative. These are single-reviewer judgments, with linguistic ambiguity
remaining possible. Completeness below is output presence, not correctness.

| Field | TP / FP / FN | Precision | Recall | Completeness |
| --- | --- | --- | --- | --- |
| Headword | 49 / 1 / 1 | 98.0% | 98.0% | 100% |
| Earliest year | 31 / 5 / 5 | 86.1% | 86.1% | 72% |
| Attestations | 24 / 18 / 18 | 57.1% | 57.1% | 84% |
| Origin class | 20 / 5 / 11 | 80.0% | 64.5% | 50% |
| Borrowing language | 3 / 0 / 4 | 100% | 42.9% | 6% |
| Senses | 22 / 20 / 20 | 52.4% | 52.4% | 84% |
| Semantic development | 0 / 0 / 8 | N/A | 0% | 0% |
| Cross-references | 8 / 24 / 31 | 25.0% | 20.5% | 64% |

The 100-entry run indexed 858 candidate headings in the 177-page H PDF.
It produced 81 unreviewed records and 19 quarantined records, with zero
invalid-heading rejections. Presence counts were 100 headwords, 80 attestation
groups, 58 origin evidence groups, 81 sense evidence groups and 61 earliest
years. Runtime was 0.890 seconds with cached page checkpoints. No GPU, paid API
or model calls were used. Candidate count is not verified dictionary coverage.

The full-mode gate requires 50 manually reviewed entries and at least 95%
precision and recall for every field, tied to the PDF and extractor hashes.
Missing metrics fail the gate. Do not reuse the fresh sample for tuning and
then call it independent. Keep the next holdout separate. Full extraction,
training and publication remain on hold.

To reproduce the sample, use the command below with `PYTHONPATH=src` and
PyMuPDF installed locally. The local visual audit generator, manifest,
judgments and diagnostic are under `artifacts/uesz-scale/`. Score the
locally reviewed judgments with `python -m csango_llm.data.uesz_audit
artifacts/uesz-scale/visual-v4/manifest.json
artifacts/uesz-scale/visual-v4/labels.json --pipeline
src/csango_llm/data/uesz.py --output artifacts/uesz-scale/visual-v4/metrics.json`
as one command. The score is reproducible from the judgments and does not
replace direct PDF review. No raw content or labels are included in Git.

## Historical pilot results

## Scalable extraction handoff

**PARTIAL**. The 100-entry pilot ran on the authorized local H PDF. Full extraction remains gated. The earlier three-entry pilot and source evidence below are preserved.

- Extractor `src/csango_llm/data/uesz.py` checkpoints PDF spans by source SHA-256 and pipeline version. It assembles entries across pages and records page ranges, raw evidence, tentative origin and donor labels, references and missing values.
- Install PyMuPDF in the local research environment, then run `python src/csango_llm/data/uesz.py artifacts/uesz-pilot/uesz-H.pdf --source https://uesz.nytud.hu/files/uesz-H.pdf --work artifacts/uesz-scale --sample 100`. The source and outputs stay local.
- The H PDF contains 177 pages. The current index detected 853 candidate headings. The seeded page-stratified sample produced 100 records, with 74 containing dates and sense evidence and 55 containing origin evidence. These are field presence counts, not accuracy or dictionary-wide coverage.
- A 30-entry, ten-stratum comparison against independently extracted PDF text was inspected. The diagnostic matched 18/30 earliest years, found 29/30 headings, and matched 17/19 present origin spans and 22/23 present sense spans. The reference matcher can confuse cross-references and repeated headings. These diagnostics do not establish 95% field accuracy. Direct visual review of all 30 entries remains outstanding.
- Earlier boundary detection produced 967 and 671 candidates in exploratory runs. Heading recognition and cross-reference handling still need correction. Do not treat the sample as a validated release.
- The extractor records rejected headings and summary metrics locally. Full mode requires a local, manually completed gate report tied to the PDF and extractor hashes, with at least 30 reviewed entries and at least 95% for each required field. No passing report was produced, so full extraction was not run.
- C02–C08 can inspect the local JSONL format for integration planning. Review the raw evidence and source references before consumption. Research approval is owner-reported. Training, external processing and redistribution remain unconfirmed.
+
## Authorized research pilot

The owner reports official approval for research use and instructed ÚESz extraction. This supersedes the earlier research-use hold. The written permission document and its detailed scope have not been supplied to this workspace. Confirm training, redistribution, external processing and release rights separately before those activities. The permission email remains unsent.

Downloaded one official [H PDF](https://uesz.nytud.hu/files/uesz-H.pdf) using the published download route. Local files are in ignored `artifacts/uesz-pilot/` and are excluded from the PR. No website scraping or undocumented XML endpoint was used. Request XML delivery separately if needed.

| Pilot check | Measured result |
| --- | --- |
| PDF size and pages | 7,579,275 bytes, 177 pages |
| SHA-256 | `48ed6445619a90f53bc59b6586344b522c012c388be0d696e1c2a5ad6e021fbf` |
| Selected entries | 3, from PDF page 2 |
| First year / origin label / page | 3/3 each |
| Sense-year pattern matches | 2/3 entries |
| Parsing runtime | 0.889 seconds, excluding download |

Run `python artifacts/uesz-pilot/pilot.py` from the repository root with PyMuPDF available. The local script extracts the three selected entries into `pilot.json` and writes `summary.json`. It uses heading boundaries and the A: date, origin marker and numbered sense patterns. Three expected origin labels were checked against the displayed page. These are exploratory outputs. Date qualifiers, homonyms, sense boundaries and donor-language chains need review before use. The pilot has no general coverage estimate and does not establish dialect attestation.

No model calls, GPU use or paid services. No raw PDF, extracted entries or model artifacts are committed. C02 can record owner-reported research approval and the outstanding scope checks. C04–C08 can use the reviewed pilot as an etymology input once their own rights and schema gates are satisfied.

## Earlier permission assessment


**PARTIAL**. Etymological evidence is P0. The earlier extraction hold was superseded by owner-reported research approval and the pilot above.

## Evidence checked 2026-12-29

- [Official search](https://uesz.nytud.hu/) provides interactive headword and advanced search. The site displayed 25,995 words in 9,860 entries and a last-modified date of 2025-08-14. These are site-reported counts, not acquired records.
- [Search help](https://uesz.nytud.hu/advancedhelp.html) describes headword, historical forms, sources, date intervals and qualifiers, origin types, donor languages and the language-reform flag. XML is described as the underlying structure. No public XML export, API contract or automated-access permission was found in the inspected pages.
- [Downloads](https://uesz.nytud.hu/downloads.html) offers searchable PDFs for personal use and links to the legal notice. The [legal notice](https://uesz.nytud.hu/index.html?uuid=c1c219df-7c44-1014-a8d2-ae24c20aeb7e) reserves rights and requires prior written publisher permission for copying, reproduction or storage in a data-processing system. Personal PDF download permission does not establish project reuse rights.
- [Institutional announcement](https://nytud.hu/esemeny/az-uj-magyar-etimologiai-szotar-bemutatoja) confirms the XML-based database and public reading interface. It does not grant access to the XML.

## Lookup and field mapping

One indexed official entry was inspected through the public search result [entry permalink](https://uesz.nytud.hu/index.html?uuid=b2cf260c-7c44-1014-a8d2-ae24c20aeb7e). Direct reopening of that permalink failed in the browsing tool. This was a reading check only. No entry was downloaded or stored. For manual reading, use the home search, select the headword and use the entry's permanent-link control.

| Visible information | Proposed field after permission |
| --- | --- |
| Headword and homonym number | `headword`, `homonym` |
| Historical form and source | `attestations[].form`, `source_ref` |
| Date with before/after/circa qualifiers | `date_raw`, nullable `year_min`, `year_max`, `qualifier` |
| Historical sense | `senses[]` with source and date where supplied |
| Etymological explanation and donor language | `etymon`, `origin_class`, `donor_language`, `uncertainty` |
| Language-reform marker | `language_reform` (nullable when unknown) |

These are proposed local field names, not an observed XML schema. Preserve original date qualifiers and distinguish missing values from negative findings. An earliest attestation is not a coinage date. General Hungarian etymology does not establish Northern Csángó usage.

For example, the indexed entry identifies headword `e`, homonym `2`, and a historical date qualified as after 1416. In a future authorized mapping this would give `headword=e`, `homonym=2`, `year_min=1416`, `year_max=null`, `qualifier=after` with the open-bound convention recorded. This is a mapping illustration only. Confirm the publisher's date semantics before treating bounds as inclusive or exclusive.

## Rights and decision

Interactive reading is available. Personal PDF download is explicitly offered. Project collection, copying, storage, structured derivation, LLM processing, training, evaluation and publication or redistribution remain unapproved. No automated queries, scraping, bulk downloads or downstream use are authorized by this review. Obtain written permission specifying each action before extraction.

If permission arrives, confirm the approved delivery channel, scope, retention and release restrictions. Start with a small authorized sample, record source identifiers and access date, validate field mapping and provenance, and only then consider expansion. Keep restricted material in approved private storage and out of Git.

## Unsent permission request

**Subject** ÚESz research-use and XML permission inquiry

Dear Nyelvtudományi Kutatóközpont,

We are conducting a noncommercial Hungarian–Northern Csángó translation proof of concept. May we access a small, agreed subset of ÚESz in XML or another authorized machine-readable format? Please specify whether collection, private storage, field extraction, derivative features, model training and evaluation are permitted, and whether aggregate results or derived artifacts may be published. We can comply with limits on volume, retention, attribution, access and redistribution. Please advise on the appropriate access method and written terms.

Thank you.

## Handoff

No corpus acquired, no hashes or training records produced. No paid services, GPU or model calls used. C02 may record ÚESz as permission pending. Request remains unsent. Default-branch CPU CI configuration was inspected. Branch protection was not verified. Git integration is available through the GitHub connector on `wp/c01-etymology-access`; local `.git` metadata remains empty.
+
## Permission request for owner approval

Verified institutional recipient: `linginst@nytud.elte.hu`. The [ELTE directorate](https://nytud.elte.hu/igazgatoi-titkarsag) publishes this address. The [ÚESz editor](https://uesz.nytud.hu/index.html) is Gerstner Károly. Ask the directorate to route the request to the responsible rights holder or editor. No personal authority to grant rights has been verified.

**Tárgy** Engedélykérés az Új magyar etimológiai szótár kutatási célú XML-felhasználásához

Tisztelt Kutatóközpont!

Egy nem kereskedelmi, magyar–északi csángó gépi fordítási kutatási prototípushoz szeretnénk az Új magyar etimológiai szótár egy előzetesen egyeztetett, kis részhalmazához XML vagy más géppel olvasható formátumban hozzáférni.

Kérjük írásos tájékoztatásukat arról, hogy engedélyezhető-e az adatok letöltése, kutatási célú tárolása és automatizált feldolgozása, valamint a címszavakból, adatolásokból, eredetmagyarázatokból és jelentéstörténeti adatokból származtatott nyelvi jellemzők előállítása. Kérjük külön jelezzék, hogy e jellemzők felhasználhatók-e modell tanítására és értékelésére.

Kérjük az engedély terjedelmének, az engedélyezett hozzáférési módnak, a forrásmegjelölés és megőrzés feltételeinek, valamint az összesített eredmények, származtatott adatok és modellsúlyok esetleges közzétételére vonatkozó korlátozásoknak a megjelölését is. A nyers szócikkeket nem kívánjuk nyilvánosan terjeszteni. Ha más illetékeshez kell fordulnunk, kérjük, irányítsanak hozzá.

Köszönjük segítségüket!

Üdvözlettel  
A CsángóLLM kutatási projekt csapata

Draft only. Owner approval is required before sending. Confirm the sender identity before sending.

## Alternative source comparison

Evidence checked 2026-12-29. Coverage is estimated potential scope, with no measured overlap with project vocabulary. No bulk acquisition was performed.

| Source | Coverage and fields | Access and extraction | Rights evidence and decision |
| --- | --- | --- | --- |
| [English Wiktionary Hungarian via Kaikki](https://kaikki.org/dictionary/Hungarian/index.html) | Site lists 72,929 distinct word forms. Etymology and donor languages vary by entry. Sense glosses available; earliest dates often absent. | JSONL advertised, 563.1 MB postprocessed. Prefer [raw extracts](https://kaikki.org/dictionary/rawdata.html) for etymology templates and source traceability. Filter Hungarian and retain revision links. | [Wiktionary terms](https://en.wiktionary.org/wiki/Wiktionary:Copyrights) provide CC BY-SA 4.0/GFDL with attribution and exceptions. Preserve attribution and share-alike for adapted text. Review third-party quotations separately. Best machine-readable candidate, conditional on training/release review. |
| [Szarvas–Simonyi, Magyar nyelvtörténeti szótár](https://mek.oszk.hu/07000/07026/pdf/nyelvtort1.pdf) | Three volumes covering older Hungarian through the language reform. Forms, dated citations and senses, with limited origin analysis. | PDF route. OCR or text extraction after rights clearance, followed by page verification. | Original 1890–1893 edition is a public-domain candidate. Verify edition, scan and repository terms before processing. Complementary historical evidence. |
| [Czuczor–Fogarasi, A magyar nyelv szótára](https://mek.oszk.hu/05800/05887/pdf/) | Six nineteenth-century volumes. Definitions and historical usage, with dated evidence uneven. Etymologies require modern verification. | PDF scans. The [1864 volume record](https://commons.wikimedia.org/wiki/File:A_magyar_nyelv_Sz%C3%B3t%C3%A1ra_(IA_amagyarnyelvszt01fogagoog).pdf) marks that scan public domain. MEK also has a browsable edition whose XML rights are unverified. | Prefer explicitly public-domain scans after verifying each volume. Do not assume the separate electronic edition is freely reusable. |
| [Gombocz–Melich, Magyar etymologiai szótár](https://idovonal.mta.hu/megjelenik-gombocz-zoltan-es-melich-janos-munkaja-a-magyar-etymologiai-szotar-elso-kotete/) | Dedicated etymologies and donor languages, 1914–1944, incomplete through geburnus. | Bibliographic lead verified. No complete authorized machine-readable edition located. Locate original scans and assess OCR and edition rights. | Mixed authorship and publication dates require jurisdiction and volume-specific review. Hold extraction pending clearance. |
| [TESz / EWUng](https://mnyfi.elte.hu/media/51/3f/5f101a00c55d1200ed50253fc6c4c1ec40e5a45a7b9258851fe3bf071fcc/MNyFI_Szotarlista_2024.pdf) | Broad scholarly historical etymology and attestations. | Publisher/subscription access listed. No authorized bulk export verified. | No open processing or training grant found. Seek permission if needed. |
| [Gerstner, ÚESz research article](https://epa.oszk.hu/00600/00691/00132/pdf/EPA00691_mtud_2014_09_1029-1037.pdf) | One methodological publication with examples, limited lexical coverage. | PDF, manual citation review. | Public reading does not grant training rights. Use as a bibliographic lead and obtain permission for protected text reuse. |

## Independent route and gates

Start with Wiktionary/Kaikki as the candidate for origin classes, donor languages and sense information. Preserve source revision, license and per-entry uncertainty. Use verified public-domain historical scans to check dated forms and semantic development where available. Neither establishes Northern Csángó attestation or modern native acceptance.

For C04–C08, this route can support a bounded etymology pilot independently of ÚESz permission, subject to owner approval of license handling and a measured sample. No coverage percentage or training readiness is established yet. Compare a predeclared small vocabulary sample against both sources, record matched and missing fields, and retain conflicting explanations. Keep unknown earliest dates null. Exclude incompatible quotations and unverified editions. If training or redistribution rights remain unresolved, restrict to approved research use and escalate the gap before training. Track separate rights for collection, storage, derivation, training, evaluation and release.



## Version 8 diagnostic and acceptance decision

C01 remains PARTIAL. The 95% precision and recall requirement still applies
to all eight fields. Full extraction remains gated. The prior v6 visual
screen was used for development and cannot certify v8.

On the reused 50-entry screen, v8 increased reported-year presence from
17 to 23 by retaining undated prose continuations separately. Six changed
years were unscored against the prior codes. Numeric or qualified continuations
remain unresolved. Explicit qualified borrowing labels are recognized.
These changes do not establish linguistic correctness.

A new page-stratified 50-entry PDF-text diagnostic used seed 812943 and
excluded 398 prior ordinals. It used the local H PDF and the v8 parser.
The reference rules use a separate plain-text pass with shared entry
boundaries. They are automated and have not received independent visual
or linguistic review.

| Field | Scored / 50 | TP / FP / FN | Precision | Recall | Output present |
| --- | ---: | --- | ---: | ---: | ---: |
| Headword | 50 | 33 / 17 / 17 | 66% | 66% | 50 |
| Earliest year | 23 | 16 / 0 / 0 | 100% | 100% | 30 |
| Origin class | 32 | 15 / 0 / 0 | 100% | 100% | 18 |

The remaining 27 year and 18 origin cases were unscorable by the reference
rules. Headword discrepancies may include PDF clipping or line-layout
differences. The five other fields have no fresh reference scores.
The diagnostic cannot authorize full extraction or public linguistic data.

Reproduce with `python -m csango_llm.data.uesz_proxy PDF PRIOR_MANIFEST --work
PRIVATE_WORK`, using the prior v6 manifest and local PyMuPDF. The local
diagnostic ran in 12.625 seconds with no GPU or paid API calls. Keep PDF,
checkpoints and review material local. Obtain independently reviewed
entry boundaries and field references on a fresh holdout before promotion.

The publisher describes an XML database and searchable PDF and web views.
The public web interface is not a bulk XML license. Request a permitted
structured export and action-specific rights from the custodian.
[Publisher downloads](https://uesz.nytud.hu/downloads.html) and
[database description](https://hun-ren.hu/tudomanyos_hirek/az-nytk-ban-bemutattak-az-uj-magyar-etimologiai-szotar-xml-alapu-elektronikus-adatbazisat-107754)
identify the available routes. [Kaikki](https://kaikki.org/dictionary/Hungarian/index.html)
offers structured Wiktionary data with separate
[attribution and share-alike terms](https://en.wiktionary.org/wiki/Wiktionary:Copyrights).
It can supply candidate Hungarian etymologies after revision and license
review. It does not establish ÚESz accuracy or Northern Csángó equivalence.
