# MoMa access and rights decision

Owner reported written permission on 2026-12-30 for MoMa use in sole personal, noncommercial research. The owner reports broad use rights in that scope. Original permission stays private. Local research training and evaluation may be prepared within that scope. Public corpus or model releases are outside this authorization. Third-party LLM processing remains unconfirmed.

Historical assessment on 2026-12-29. **Internal research acquisition authorized by owner; source reuse rights unverified at that time.** The policy permits bounded research collection and local retention from publicly accessible material. Source terms, access controls and privacy restrictions still apply. Training, evaluation and derivative release remain separate decisions.
The earlier UI investigation below remains useful background.

## Document-first route

The public [navigation script](https://lejegyzes.moma.nytud.hu/kutatopontok.js)
maps Jugán to `m4_71/index.html`, Kelgyest to `m4_68/index.html` and
Szabófalva to `m4_69/index.html`. Each village index contains explicit
`winOpen` links to interview pages. Discovery found 6, 3 and 4 links respectively.
The first linked interview in each index returned HTTP 200 and parsed in memory.
An earlier guessed Kelgyest `_01` path returned 404; use the actual links.
The complete HTML contains the original annotation markup and audio links.
The importer never requests audio. Paragraphs are a convenience view and do
not establish speaker turns, dialect or translation alignment. A separate
`index_simp.html` link was observed; it is not assumed to be normalized text.

Run `python -m csango_llm.data.connectors.moma.collect` with `PYTHONPATH=src`
to reproduce index discovery. For a bounded private research export, use --output artifacts/moma-private --limit 3 --internal-research. For separately documented authorization, add
`--output artifacts/moma-private --limit 3 --collection-authorized --storage-authorized --authorization-reference RECEIPT_ID`.
The receipt reference must identify the applicable permission. Output includes
identifying material potentially present in the source HTML and must remain
restricted. These flags do not authorize training or evaluation. Requests use
one-second spacing, a size limit and no redirects. Existing output directories
are rejected. An interrupted export may leave a partial directory.

The bounded test parsed three pages without retaining content. See the B01
receipt for measured counts and timing. Full coverage, speaker grouping,
language filtering and reuse rights remain unverified.

## Evidence and route

* [Project](https://moma.nytud.hu/) describes Tánczos Vilmos's interviews, including family names, historical events and linked recordings. Material includes spontaneous interviews and fixed texts; it is not parallel Hungarian translation data.
* [Official search guide, v1.0, 2025-01-28](https://moma.nytud.hu/keresesi_utmutato.pdf), pp. 1–4: public NoSketch Engine search; original and normalized attributes, morphological searches, sentence tags, metadata and links to complete interviews. Concordances can be saved. The guide documents `[beszelo="ak"]` as a respondent filter on KWIC, not a guarantee of correct speaker classification.
* [Public corpus UI](https://corpus.moma.nytud.hu/#concordance?corpname=moma): selected MOMA. Advanced → CQL → `[word="ura"] within <s/>` → Go returned 61 token matches, four pages at 20 rows/page. This tests sentence containment, not extraction of whole utterances. Results showed place labels, KWIC and literal `<s>` boundaries in context. The first page included Kelgyest and Szabófalva; results also included other strata and Romanian speech. Matches are not distinct documents or speaker counts.
* UI Download panel offered TXT, CSV, XLSX and XML, a first-row count and context size (default 100). These are concordance exports; no full corpus download was documented or performed. The public hash route is client state, not a backend API endpoint. No backend response schema or rate limit was verified. No pagination or bulk requests were made. Respect any UI download limits; ask custodians for a permitted document export and limits.
* [Transcript collection](https://nlp.nytud.hu/csango/) and [transcription standard](https://nlp.nytud.hu/csango/lejegyzes.html): the guide describes links from result metadata to complete interviews. The project also links [Lejegyzések](https://lejegyzes.moma.nytud.hu/); direct access could not be verified in the web reader. A document export format and reliable utterance IDs remain unverified.
* [Institutional description](https://nytud.hu/esemeny/beszelgetesek-moldvabol-morfologiailag-annotalt-online-keresheto-magyar-nyelvjarasi-korpusz-epitese): phonetic transcription, automatic simplified transcript, normalized form, morphological disambiguation and lemmatization; notes and interpretations. Normalization is a search aid, not standard Hungarian translation. Preserve original and normalized layers separately. The guide describes `s` as a small text unit; do not assume one sentence equals one speaker turn. Speaker codes, overlap and Romanian passages require review.
* [Map instructions](https://moma.nytud.hu/terkep) document Frequency → Advanced → place and coordinates → Go → Download CSV. This is aggregate frequency export, not transcript export. No village volume counts were measured. [Tánczos's presentation](https://mta.hu/data/dokumentumok/i_osztaly/1_osztaly_szekfoglalok/Tanczos_Vilmos_kulso_tagi_szekfoglalo_20260216.pdf) reports 20 hours from 50 villages; this is a reported collection figure, not a verified searchable subset or usable training volume. The UI displayed 169,156 words for MOMA; this is corpus wide, not Northern Csángó coverage.

## Place mapping

[Project search](https://moma.nytud.hu/kereses) lists the exact labels below. [Dialect classification](https://geolingua.elte.hu/about/tanci/peti_tanczos_csangos_2012.pdf) identifies the core villages; place membership alone does not establish a speaker's dialect.

| Source label | Treatment |
|---|---|
| Szabófalva | Core candidate; Săbăoani |
| Kelgyest | Core candidate; Pildești |
| Jugán | Core candidate; Iugani |
| Balusest | Separate historical lead; Bălușești |
| Tráján (Újfalu) | Separate lead; do not conflate with other Újfalu labels |
| Ploszkucény | Separate enclave lead; classification needs validation |

Other villages remain separate. No per-village counts measured. The Dec 27 registry `northern_csango_source_registry.json` was referenced in the assignment; its file was unavailable locally, so its contents and checksum were not verified.

## Rights and handling

| Action | Decision |
|---|---|
| Public interactive viewing | Observed available |
| Collection / bulk download | Source rights unknown; internal research authorized by owner |
| Local storage and retention | Source rights unknown; internal text research retention authorized by owner; audio excluded |
| External LLM processing | Unconfirmed for third-party services; obtain source-specific evidence before sending text |
| Training / evaluation | Owner-reported permission for sole personal noncommercial research; record private evidence reference and scope |
| Derivatives / public redistribution | Commercial publication excluded; public releases not authorized by owner |

No license granting these uses was found in the reviewed project page, guide or institutional description. Public viewing and download buttons do not grant reuse. Collection consent, privacy basis, permitted recipients and rights holders need confirmation. Do not publish interview text, identities, audio or coordinates linked to individuals. If permission is obtained, use pseudonymous document and speaker groups, restricted storage, role and language checks, and grouped splits before any augmentation.

## Next steps

Retain research exports privately under the owner policy, with factual rights metadata. Request documented permission before public redistribution or other uses requiring it. Prefer a sanctioned document export with
stable IDs, speaker roles, place, original and normalized layers, boundaries and
annotation definitions. Confirm rate limits and each downstream use separately.
