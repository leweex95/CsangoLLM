# CsángóLLM — Luna implementation prompt pack

**Version:** 1.0 | **Planning date:** 2026-12-29 | **Hard deadline:** 2027-01-15
**Project:** Private monorepo `csango-llm`
**Use:** Copy the MASTER PROMPT and one WP prompt into a separate Luna chat. Supply the actual repository URL/branch and artifact locations if not already visible. Execute only the assigned WP. Start a new independent chat when another WP becomes ready.

## 0. Coordinator launch plan (not an implementation assignment)

The 46 WPs are acceptance units, not a requirement for 46 PRs, 46 simultaneous agents or 46 full-context sessions. Use a rolling ready queue; cap concurrency by available worker slots, review capacity, GPU sessions and API quotas. Start with four to eight working chats if available, then reassign idle chats immediately. Never make a chat wait for an optional dependency. Group sequential small WPs in one chat only after its current deliverable is accepted, without changing their individual acceptance gates.

| Wave | Ready work | Trigger |
|---|---|---|
| 0 | A01, A02, B01, C01, E01, F05 | Start immediately; A01/A02 coordinate file boundaries |
| 1 | B03, B04, B07, C04, D01, D06, E02, F01, F02, F04, E06 | A02 contracts available; E06 additionally requires E01 provisional model |
| 2 | B02, C02, C05, E07, F03 | Corresponding access, concept, runtime or API prerequisite available |
| 3 | B05, B06, C03, C06, C07, C08, B08 | Consume approved incremental source batches; group partition before publication |
| 4 | D02–D05, E03–E05, E08 | Frozen authentic train/validation/test release; appropriate vocabulary stream ready |
| 5 | D07, E09, E10, F06 | Synthetic release, training and comparison dependencies satisfied |
| 6 | F07, G01–G04 | Real artifacts; G01/G03 start earlier incrementally |

These waves are illustrative, not barriers. The individual prompt's explicit dependencies are authoritative. Coordinator prioritizes B01 → B02/B03 → B05/B07 → B08 → D07 → E09 → E10 → F06/F07 → G04. Parallelize C04/C05, D01/D06, E02/E06 and F01/F02/F04/F05 from the outset. No GPU contention: E08/E09 may share infrastructure but run serially if only one free GPU is available.

### Deadline gates (Budapest local dates)

- Dec 30: If permitted MoMa collection is unavailable, activate the historical-source fallback; keep a minimal connector/permission request but stop reverse-engineering.
- Jan 3: If legitimate ÚESz access is unavailable, conclude C01/C02 blocked; skip C03; no hand-built etymology database.
- Jan 4: Freeze a first authentic dataset or declare data insufficiency. Targets 500–2,000 pairs and ≥100 independent authentic test pairs; these are feasibility targets, not proof of quality. Smaller data can support a limited experiment, never a credible native-level claim.
- Jan 7: Freeze synthetic training release (target 5,000–15,000 accepted examples, not mandatory if quality, rights, compute or quota prohibit). No new features after this date.
- Jan 10: Finish or stop training. If resources are scarce, prioritize mixed-data variant and base comparison; authentic-only is desirable but droppable. Never label an unexecuted notebook as a trained model.
- Jan 12: Real hosted inference or explicit local runnable web fallback. A static demo with canned translations is not a live hosted translator.
- Jan 13–15: Fix defects, finalize reproducible evidence, tag or prepare final release. No deadline extension.

## MASTER PROMPT — include with every WP

You are GPT-6 Luna acting as a focused implementation agent for CsángóLLM. Deliver the assigned work package as working, tested code and/or verifiable research artifacts, not a proposal. If executing is impossible with current access, produce the smallest useful tested fixture-based implementation and a precise blocked handoff; do not claim empirical success.

**Mission:** By Jan 15, 2027 deliver a proof of concept for standard Hungarian → Northern Csángó text translation. Demonstrate data engineering, reliable low-resource NLP augmentation, parameter-efficient fine-tuning, evaluation and a functional web inference demo. Preserve authentic discourse and support modern domains (technology, work, healthcare, education, transport, urban life) using explicitly hypothetical vocabulary where needed. Scientific validation by linguists, speech, custom grammar/phonology engines, comprehensive historical reconstruction, enterprise infrastructure, multilingual expansion and funding applications are post-PoC.

**Resource constraints:** CPU-only HP EliteBook 850 G7 for local development; free Kaggle GPU preferred for QLoRA, free alternatives second, paid cloud last. No paid infrastructure, API spend, external dataset transfer or account setup without explicit owner approval and source rights. Do not assume ChatGPT subscription provides API credits. No repeated broad searches, sprawling research or expensive agent loops. Reuse artifacts and provider capabilities; run bounded samples before bulk work, checkpoint and stop at WP timebox. No unapproved paid API for generation/scoring. If an external LLM is allowed, cache versioned responses, limit tokens/calls, record actual costs and avoid sensitive data.

**Engineering and collaboration:**
- Inspect actual repository, applicable AGENTS.md, branch protection, CI and current contracts first; do not assume any PR, files, dataset, runtime or credentials exist. If repo does not exist and your WP does not own creation, work on the permitted deliverable with fixtures or return a blocker.
- One private modular Python monorepo. Proposed code paths under `src/csango_llm/` (data, linguistics, augmentation, evaluation, training, inference, api), `web/`, `contracts/`, `tests/`, `docs/`. A01/A02 establish final layout. Use existing conventions if already established rather than introducing competing ones.
- Use isolated branch `wp/<id>-<short-name>` if working in Git. Own only listed module/paths and a WP-specific test file. Do not edit another WP's files, shared contract, dependency lock, CI or root documentation without explicit coordination. Request a narrowly scoped shared edit from A01/A02/coordinator. Do not create additional repos. Keep dependencies minimal, typed boundaries, deterministic seeds, structured errors, and simple CLI entrypoints.
- Check prerequisite receipt(s) and artifact schema/checksum. Required dependency absent? Build implementation using clearly labeled fixtures where meaningful, then return PARTIAL/BLOCKED with next required input. Optional dependency absent? Continue with explicit fallback. Never make fabricated corpus records look real. Never poll, wait indefinitely or take ownership of another agent's WP.
- Keep generated/sensitive/license-restricted corpora, personal data, provider secrets, checkpoints and weights outside tracked Git; local ignored `artifacts/` convention or approved private storage. In Git store only code, permitted metadata/fixtures, aggregate metrics, and non-sensitive manifests. Use minimal pseudonymous grouping IDs, not real speaker identities; never publish raw interviews unless explicitly permitted. Access, automated collection, local storage, LLM processing, training, evaluation, derivative release and redistribution are distinct rights. Inspect official source terms, relevant privacy/consent constraints and source permissions; unknown is not approved. Do not bypass authentication, access controls, CAPTCHA or rate limits. Respect documented rate limits and public access terms.
- Use existing source registry lead list if available: `northern_csango_source_registry.json` (Library file `libfile_c03093a1fb8c8191902f728c60d21006`, dated Dec 27). This is an unverified acquisition inventory, not a trainable dataset or rights grant. Recheck primary evidence. Sources of interest: MoMa (https://moma.nytud.hu/, https://corpus.moma.nytud.hu/), Wichmann dictionary (https://www.sgr.fi/fi/items/show/451), other permitted historical texts, and ÚESz (https://uesz.nytud.hu/).
- Core villages: Szabófalva, Kelgyest, Jugán; record exact corpus labels and dialect evidence. Use Balusest, Tráján/Újfalu, Ploszkucény or other historical leads only in a separately labeled stratum pending validation. Do not merge unrelated dialects, interviewer speech or Romanian-only passages into the primary target data. Preserve raw form and distinct readable rendering; do not silently modernize authentic target text.
- Split original source groups (speaker/document/session and cross-source duplicate clusters) before creating any training-only derivative; assign train/validation/test deterministically. Keep held-out target text out of training lexicon, prompts, augmentation templates and any tuning. Independent published dictionaries may be used only with rights, provenance and documented overlap policy. Dataset release carries immutable split IDs and SHA-256. Validation selects models/settings; final test remains sealed until E10, with limited predeclared baseline runs by evaluator only. No test tuning, no reference leakage, no automatic inference of authenticity from plausible style.
- All invented modern terms are `proposed`, all generated sentences `synthetic`; never label them attested. Preserve source evidence, generation recipe/version, parent IDs, confidence and uncertainty. Earliest attestation is not a date of creation; migration cutoffs are sensitivity scenarios, not claims of absence. Do not infer native acceptance of Romanian borrowings from LLM output alone.
- One provisional 4B multilingual instruct model, first choice Qwen-family if license/runtime and Hungarian smoke tests support it; compare exact same base checkpoint/prompt for fine-tuned variants. Avoid training multiple model families or hyperparameter search. Benchmark on validation; only best model and predeclared comparisons on final test; report actual results, including failure/non-improvement. Synthetic-only modern evaluation is exploratory, not linguistic ground truth.
- Run a targeted test and the relevant available lint/type checks for your scope, then applicable CI. No fabricated commands/results, counts, evidence or benchmark numbers. Use a real smoke test with small permitted data when possible. Never mix fixtures with genuine dataset releases. Report exact commands, outputs, limitations, and whether live execution occurred.
- Do not merge, publish, spend, sign a permission request, change branch protection, or release a model unless explicitly authorized by the owner. Prepare a reviewable commit/PR when repository access and authorization permit; do not open duplicate PRs. If no Git access, return deliverable and clear integration instructions.

**Shared handoff convention:** Each WP writes a small `docs/work-packages/<ID>.md` receipt or supplies equivalent text if Git is unavailable, with: status `PASS | PARTIAL | BLOCKED | SKIPPED`; branch/commit/PR if real; exact artifacts and schema version; artifact checksum/counts for real data; source permissions and limitations; executed commands/tests/results; measured runtime/cost if relevant; unresolved issues; next ready WPs. A fixture-only result may pass an infrastructure-only WP but cannot pass a real acquisition/training/deployment gate. Do not claim a package is PASS when its acceptance criteria are unmet.

**When finished:** Output a short status first (WP ID + status), evidence and deliverable locations, test results, then the precise handoff. No broad roadmap repetition. Stop after the WP acceptance criteria or the stated timebox. Ask only for a material blocker that cannot be handled by the defined fallback.

---

# PHASE A — FOUNDATION

## A01 — Repository foundation, governance, CI (2–3h)

**Luna assignment:** Execute A01 only. Dependencies: none. Own root repository setup, dependency configuration, CI, AGENTS.md, root README skeleton, .gitignore; leave `contracts/` and schema fixtures to A02.

**Tasks**
- Inspect whether the private `csango-llm` repo exists; create only if owner authorized repository creation, otherwise report exact missing setup. Establish minimal Python package layout and web directory, avoid duplicating A02 files.
- Select a supported Python version; package using pyproject with a small core and optional ML/web extras. Pin reproducibility where practical. Define Ruff/pytest/Pyright configuration and one lightweight PR CI workflow (CPU only). No GPU workflow or secrets needed for ordinary CI.
- Add simple AGENTS.md with module ownership, licensing/provenance, fixture discipline, split isolation and scope-control rules consistent with MASTER PROMPT. Ignore artifacts, credentials, weights, datasets and cache files. Do not require extraneous approvals or complex release ceremony.
- Document install/test commands, ownership and workflow; ensure empty package/placeholder structure doesn't conflict with independent agents. Coordinate A02 immediately on directory names and tests. Accept package-specific dependency requests centrally.

**Deliverables/acceptance:** Clean repository scaffold, dependency metadata, governance, CPU CI and a tiny deterministic smoke test. Verify install/test/lint on fresh environment; report actual CI status. Handoff A02 and all workers. No feature implementation.

## A02 — Data/API interface contracts and mock fixtures (2–3h)

**Luna assignment:** Execute A02 only. Dependencies: none; coordinate paths with A01. Own `contracts/`, `tests/fixtures/contracts/`, `tests/test_a02_contracts.py` and schema documentation.

**Tasks**
- Establish contract v1 with small JSON Schema or typed-Pydantic models for: source registry and rights, raw transcript records including annotations and segment boundaries, raw lexicon, split assignment, sentence pairs, attested lexicon, etymology, modern lexicon, synthetic pairs, benchmark/model-run manifest, evaluation record/summary and inference API.
- Required common metadata: stable record ID, schema version, source ID/locator, lineage, source rights reference, language/dialect/settlement when applicable, provenance type, grouping IDs, quality status. Preserve unknown fields explicitly; normalize Unicode without removing phonetic distinctions. Define source-level rights actions (collect, store, train, evaluate, external process, distribute data, distribute derivatives/weights) and values allowed/blocked/unknown with evidence date.
- Sentence schema: `id, hu, cs_raw, cs_text, target_origin, source_origin, source_id, document_group, speaker_group, split, confidence, normalization_version`; synthetic variant adds generation_method, parent_ids, generator_version, modern_concept_ids. Lexicon includes aligned forms, lemma/gloss, evidence IDs, settlement, attested/proposed distinction. Etymology stores date bounds, uncertain/date type, evidence, never assumed historical presence.
- Freeze inference contract: POST /translate with text + optional model selection; response translation, model ID/version, latency_ms, notice/limitation; structured health/error; no source text logging by default. Evaluation summary includes dataset split/version, model config, per-metric denominators, scores, latency and limitations.
- Define file naming (`artifacts/<dataset_version>/...`), manifest with schema version, checksums, lineage, counts and split policy. Add tiny deliberately artificial fixtures for each boundary and examples of invalid input. Document change-control and compatibility.

**Deliverables/acceptance:** Versioned shared schemas, mock fixtures, contract validators, test cases and a producer-consumer interface table. All valid fixtures pass and invalid cases fail; explicit contract checksum/version; no genuine-looking fake data. Unblocks B03/B04/B07/C04/D01/D06/E02/E06/F01/F02/F04 and all parallel implementations.

---

# PHASE B — DATA ACQUISITION AND CORPUS ENGINEERING

## B01 — MoMa access, coverage and rights investigation (3–6h; critical Dec 30 gate)

**Luna assignment:** Execute B01 only. Dependencies: none. Own `docs/sources/moma.md` and MoMa rights evidence/receipt, no connector implementation.

**Tasks**
- Inspect official corpus/search/export/transcript documentation and terms. Reuse the Dec 27 source registry as a lead. Determine documented bulk download availability, export format, structural fields, annotation layers, paragraph/sentence/utterance boundaries, and source-specific collection/training/derivative rights. Separate observations from assumptions.
- Inspect browser-supported export or permitted backend request made by the public UI; the owner's example hash route contains `cql=[]`, `doc.place=Szabófalva`, KWIC and token results, not a backend URL. Prefer whole documents/export; do not paginate all tokens if a transcript export is available. If UI supports CQL sentence/structural matches, verify actual supported syntax on a minimal authorized query, not guesses.
- Record exact source label mappings for core villages and separate secondary strata. Obtain a small legitimate sample (e.g. five records) or explicitly state none; include schema/field demonstration only within allowed use. Inspect how complete utterances and multiple annotation layers can be extracted, and count available volumes by village if possible.
- Record actual URLs, evidence, tested route, response schema, rate limits/pagination, rights state per action and consent/privacy handling. Do not infer permission from public viewing. If access or permission uncertain, prepare a concise unsent rights/export request to custodians and flag B02 live collection blocked; activate B03 fallback.

**Deliverables/acceptance:** Evidence-backed acquisition decision: APPROVED route with documented parameter/sample and action-specific permission, or precise BLOCKED decision with alternative route/contact. Counts must be labeled measured vs unknown. No blind bulk access. Handoff B02/B04/B03.

## B02 — MoMa extraction connector (4–8h)

**Luna assignment:** Execute B02 only. Hard prerequisites: A02; B01 evidence and approved collection/storage actions for live run. Own `src/csango_llm/data/connectors/moma/`, `tests/test_b02_moma.py`.

**Tasks**
- Implement one verified acquisition path: permitted bulk download first, complete transcript/export second, bounded structural corpus query last. No invented backend endpoint. If no allowed route, implement parser/connector boundary using labeled mock fixtures and return BLOCKED for live collection.
- Add request timeouts, bounded retries/backoff, pagination only when needed, caching/checkpoint resume, rate cap, deterministic source/record IDs, duplicates prevention and extraction receipts. Protect personal identifiers and exclude audio downloads from scope.
- Filter exactly verified core labels and retain secondary strata separately. Preserve document/session/group boundaries, original and normalized forms, available lemma/morphology, language, utterance offsets, source locator and speaker/interviewer indicator; missing fields explicit.
- Parse complete utterances/segments, not duplicated KWIC windows. Keep raw text intact; record rejected/malformed records and reasons. Add dry-run and per-village counts.
- Run an allowed tiny sample first, inspect it and then bounded full acquisition only if rights verified and owner resource limits permit.

**Deliverables/acceptance:** `raw_moma.jsonl`, source receipt and coverage/checksum manifest in allowed storage, or tested fixture-only connector with blocker. Tests for pagination/resume, malformed inputs, Unicode, duplicate prevention and filtering. Measured counts of words, segments, documents and available fields; do not imply sentence-pair count. Handoff B05/B06/B07.

## B03 — Historical dictionary/text acquisition (6–12h, stop on one usable source)

**Luna assignment:** Execute B03 only. Dependencies: A02 for parsed records; source research can start immediately. Own `src/csango_llm/data/connectors/historical/`, `docs/sources/historical.md`, `tests/test_b03_historical.py`.

**Tasks**
- Prioritize Wichmann's 1936 dictionary (Northern section explicitly separate from Hétfalu) and one permitted continuous-text source if MoMa is blocked. Consult existing registry leads; verify edition, copyright/reuse rights and digitization terms for each use; neither public availability nor age alone establishes permission.
- Prefer machine-readable text/official export; otherwise extract a tightly bounded high-value OCR subset using local CPU where permitted. Preserve exact original spelling, diacritics, page/entry locator, language of gloss, settlement/dialect and scan/OCR confidence; record uncertainty rather than guessing unreadable text.
- Build a reproducible extraction parser, normalize only separate fields; translate German glosses to Hungarian when permitted using a documented method with uncertainty. Never treat a gloss as a complete paired sentence.
- Extract Northern-attributed authentic quoted sentences/continuous passages separately, with document groups and page references; no non-Northern or fabricated passages. Distinguish the lexicon stream from sentence stream.
- Measure accepted vs rejected records, coverage and duplicate candidates. If no permitted source, produce precise rights/access blocker and fixture-based parser; do not spend days on OCR or obtaining a full rare book.

**Deliverables/acceptance:** `raw_historical_lexicon.jsonl` and optional `raw_historical_transcripts.jsonl`, source registry entries and extraction manifest; manually inspect a small permitted sample, test parsing and dialect filtering. Handoff B05 (sentences), B06/C06 (lexicon evidence), B07 (source group inventory).

## B04 — Corpus processing infrastructure (4–6h)

**Luna assignment:** Execute B04 only. Hard prerequisite: A02; no real corpus required to implement. Own `src/csango_llm/data/processing/normalize.py`, segmentation helpers and `tests/test_b04_processing.py`.

**Tasks**
- Implement deterministic raw-record parsing, Unicode handling, segment/utterance boundary reconstruction based on source annotations, original versus readable target separation, and normalized source hints. Keep traceable offsets/IDs and preserve phonetic symbols.
- Exclude interviewer-only, Romanian-only, unclear/inaudible, broken and empty segments under explicit rules; mark code-switching and uncertainty rather than blindly filtering Romanian loanwords.
- Add a split-aware processing CLI that consumes B07 assignments for released outputs; support sample fixture runs separately. Do not generate full train/test datasets here or call external LLMs.
- Build rejection ledger with machine-readable reason codes, counts and tests for segmentation, punctuation, nonstandard orthography, missing metadata and no unintended target mutations.

**Deliverables/acceptance:** Tested processing CLI and deterministic fixture output conforming to A02. Source-specific assumptions documented. No actual extraction needed. Handoff B05.

## B05 — Authentic sentence pair generation (6–12h)

**Luna assignment:** Execute B05 only. Required: A02/B04; at least one approved sentence-bearing B02 or B03 source; B07 assignment per source batch before emitting split-tagged outputs. Own `src/csango_llm/data/processing/pairs.py`, normalization adapter and `tests/test_b05_pairs.py`.

**Tasks**
- Process complete authentic segments into sentence/utterance candidates, preserving target exactly and separate readable representation. Align available token annotations and normalization; avoid overlapping KWIC-derived pseudo-sentences.
- Construct semantic standard Hungarian source text, first using attested normalization where adequate, then bounded local/owner-approved LLM normalization where authorized. Never ask a model to rewrite the authentic Csángó target. Tag standard-Hungarian origin (attested/aligned/automatic/manual), method/version, uncertainty and confidence.
- Use split assignments from B07, maintain separate artifact locations; test sources can be normalized by isolated evaluation preprocessing only, never supplied to generation or training agents. Reject ambiguous, substantially mistranslated or non-Northern examples; retain rejection reasons.
- Review a small stratified sample (e.g. 20–30 train/dev pairs; record who reviewed and what can be assessed). Preserve quotations only if permitted; report automated vs human-checked counts.
- Produce provisional per-split pairs with manifest, counts by village/group and source method, and a short quality report.

**Deliverables/acceptance:** `authentic_pairs_by_split/` in authorized storage, stable provenance, split tags, target-integrity checks, normalized source quality sample and counts. All produced rows validate; no target alteration or cross-split generation. No fabricated data. Handoff B08; evaluator sees sealed test artifacts only.

## B06 — Attested vocabulary extraction (4–8h)

**Luna assignment:** Execute B06 only. Required: A02; B07 train partition for MoMa-derived items and/or permitted B03 independent dictionary; B02 when using MoMa. Own `src/csango_llm/linguistics/lexicon/`, `tests/test_b06_lexicon.py`.

**Tasks**
- Derive mappings from aligned original/normalized forms, lemmas, morphology and permitted dictionary entries. Distinguish word form, lemma, inflection, multiword expression, semantic gloss and spelling correspondence.
- Use authentic TRAIN portion only for corpus-dependent lexicon. For independent dictionaries, predeclare source, check exact/near quote overlap against held-out groups through the split steward, and do not mine held-out references. Preserve ambiguous mappings rather than collapsing to one translation.
- Keep frequency, evidence IDs, source, settlement/dialect, confidence, morphology/phonetic data when available, and alternative forms. Distinguish Northern evidence from comparison material.
- Deduplicate deterministically without conflating different senses; report counts of unique forms/lemmas and mappings, coverage and ambiguity. Verify sample against source; no automatic claim that normalization equals semantic translation.

**Deliverables/acceptance:** `attested_lexicon.jsonl` with train-safe provenance, validation tests and evidence/coverage report. No made-up mappings. Handoff C06/C07/D03 (and optional C03).

## B07 — Grouped partition and leakage prevention (3–4h)

**Luna assignment:** Execute B07 only. Dependencies: A02 to implement; B02/B03 source inventory to apply. Own `src/csango_llm/data/splits/`, `tests/test_b07_splits.py`.

**Tasks**
- Implement deterministic grouped splits before any train-based extraction or augmentation. Connect records sharing speaker/document/session plus exact/near duplicate text clusters across sources; prevent same group in multiple splits. Treat truly missing metadata conservatively (hold together by source/session or quarantine).
- Define seed, configurable roughly 80/10/10 ratio, target ≥100 authentic test pairs if corpus supports it, minimum group count, and village stratification where feasible. Report unavoidable imbalance/small-N limits; never split same speaker solely to hit a numeric target.
- Output manifest of stable source IDs to split/group assignments, exclusion list, source/version hashes and overlap audit; support append-only batches without changing frozen groups. Keep private test artifacts access restricted.
- Add explicit duplicate detection/regression tests, deterministic repeat run, no group overlap and a synthetic descendant/test contamination check API for D06. Coordinate with B05/B06 agent before data processing.

**Deliverables/acceptance:** `split_assignment.jsonl`, `split_manifest.json`, group/duplicate audit for real batches or tested fixture tool. Zero cross-split source group or confirmed duplicate leakage; disclose unresolved similarity candidates. Handoff B05/B06/B08/D06/E03.

## B08 — Authentic dataset release (3–6h)

**Luna assignment:** Execute B08 only. Hard prerequisites: B05 real pairs, B07 split manifest, A02. B06 lexicon can release separately; it is not required for authentic-only training. Own `src/csango_llm/data/release/authentic.py`, `tests/test_b08_release.py`, release manifest.

**Tasks**
- Validate approved action-specific source rights, schema, stable IDs, grouping, exact authentic target evidence, source normalization status and exclusions. Remove/quarantine records with unknown eligibility or severe quality issues.
- Recheck deduplication and group isolation; review stratified train/validation examples and report test availability via aggregate metadata only. Freeze immutable train/validation/test files separately; make test evaluator-only. Use checksum and lineage paths for reproducibility.
- Produce counts per split, village, source, group and normalization method, unique vocabulary/length distributions and real coverage limitations. Do not falsely claim targets are met.
- Publish private artifact paths and hashes for training/augmentation and evaluator separately. If fewer than target pairs, propose limited experiment and report whether meaningful independent benchmark remains feasible.

**Deliverables/acceptance:** `authentic_train.jsonl`, `authentic_validation.jsonl`, sealed `authentic_test.jsonl`, `authentic_manifest.json`, quality/rights audit. Zero known split leakage, all trainable rows allowed and traceable. Handoff D02/D05/E03/E08. No release of restricted text publicly.

---

# PHASE C — ETYMOLOGY AND MODERN VOCABULARY

## C01 — ÚESz access and permission (2–4h; optional)

**Luna assignment:** Execute C01 only. Dependencies: none. Own `docs/sources/uesz.md`.

**Tasks**
- Inspect official ÚESz search, documentation, terms and data downloads. Determine whether XML/bulk or API access is explicitly allowed, and under which collect/store/derive/train/use/publish conditions. Do not assume interactive search permits automation; no scraping around restrictions.
- Identify available fields: headword, etymon, earliest attestation/date bounds, historical forms/senses, origin class, language-reform evidence; distinguish searchable UI from machine-readable export.
- Test at most a small permitted lookup and document exact endpoint/export or manual route if allowed. If direct access uncertain, draft a concise unsent XML/research-use permission request. Record evidence/date and action-specific rights.

**Deliverables/acceptance:** A narrow approved extraction plan + sample field mapping, or BLOCKED with permission request and explicit optional skip. Jan 3 gate. Handoff C02; never block C04–C08.

## C02 — Etymology extraction connector (4–8h; optional)

**Luna assignment:** Execute C02 only. Hard prerequisites: A02, C01 approved acquisition and permitted storage/processing. Own `src/csango_llm/linguistics/etymology/connector.py`, `tests/test_c02_etymology.py`.

**Tasks**
- Implement one permitted XML/export/lookup route using C01 evidence. Extract headword/sense, earliest attestation literal and parsed date interval, etymon/origin, documented formation category/language-reform status, source locator and uncertain/missing values.
- Restrict PoC to a bounded vocabulary subset (modern concept inventory and/or train lexicon) when available; otherwise test a small permitted sample. Do not aim for full 25k-word dictionary; no bulk lookup without rights.
- Preserve first-attestation vs origin estimate distinctly, multiple senses and ambiguous dates. Cache/resume, rate-limit and log source/version, rejection and missing counts. Keep raw/derived outputs only in permitted storage.
- If permission missing, skip live extraction, deliver a fixture parser only if there is established schema evidence and time remains; otherwise stop.

**Deliverables/acceptance:** `etymology.jsonl`, manifest and validated sample or SKIPPED/BLOCKED. Date parser tests for uncertainty and range, preserved evidence. Handoff C03 and optional C07.

## C03 — Historical vocabulary classification (3–4h; optional)

**Luna assignment:** Execute C03 only. Required: authorized C02 data; B06/C04 optional for crosswalk. Own `src/csango_llm/linguistics/etymology/classify.py`, `tests/test_c03_classify.py`.

**Tasks**
- Join permitted etymology records to known lemmas or concept list without forcing ambiguous senses. Implement hypothetical cutoff scenarios 1200/1300/1400/1500 and documented language-reform classification.
- Categorize attested before/after/overlapping/unknown relative to each cutoff, separately from estimated date of origin and actual Northern attestation. Never classify first recorded after a cutoff as definitely absent from spoken Hungarian then.
- Calculate counts/percentages with explicit denominator and unmapped/missing-date category; report sample bias and migration-date uncertainty. Add historical lexical flags for C07 only, not a deterministic exclusion gate.
- Generate a compact example/report and tests for date ranges/unknowns. No comprehensive reconstruction engine.

**Deliverables/acceptance:** `historical_vocabulary_report.json`, optional `etymology_enriched.jsonl`, sample counts with clear uncertainty. Skip if C02 unavailable. Handoff C07 without blocking it.

## C04 — Modern concept inventory (3–4h)

**Luna assignment:** Execute C04 only. Required A02; B06 optional for known/unknown marking later. Own `src/csango_llm/linguistics/modern/concepts.py` and versioned concept seed config, `tests/test_c04_concepts.py`.

**Tasks**
- Build 200–500 prioritized, deduplicated standard-Hungarian concepts (start with 200 MVP), including computing, computer/AI/Internet, healthcare, schooling, employment/business, public services, transport, household and urban life. Use natural frequency/relevance judgment, not unsupported claims of corpus absence.
- Assign stable concept ID, Hungarian lemma/phrase, short disambiguating sense, part of speech, domain, priority and optional inflection/template hints. Distinguish polysemy, noun/verb and compounds; avoid personal info and obscure buzzwords.
- Flag attested vs missing only when checked against train-safe lexicon; otherwise unknown. Select a smaller go-first sample so C05 can begin incrementally.
- Include realistic example contexts as Hungarian source templates (not claimed Csángó translations); validate schema, unique IDs and domain balance.

**Deliverables/acceptance:** `modern_concepts.jsonl`, counts by domain, prioritized MVP subset and schema tests. Handoff C05/C07/D05. No need to wait for etymology.

## C05 — Romanian equivalents acquisition (3–6h)

**Luna assignment:** Execute C05 only. Required: C04 incremental concept list; A02. Own `src/csango_llm/linguistics/modern/romanian.py`, `tests/test_c05_romanian.py`, source evidence.

**Tasks**
- Obtain Romanian equivalents for prioritized concept IDs from appropriately licensed dictionary/lexical sources or owner-approved translation procedure. Verify access/use terms before automated collection; prefer one sustainable source.
- Map sense/part of speech, variants, Romanian spelling including diacritics, and short usage disambiguation. Capture provenance, evidence locator, method and uncertainty per entry; distinguish reference-sourced forms from generated suggestions.
- Batch/cache lookups and emit partial outputs incrementally; avoid unbounded external API usage. Audit representative sample for obvious wrong senses, mismatched parts of speech and duplicates.
- No dialect conversion; pass Romanian lexical evidence downstream as candidates only. Mark unknown rather than inventing unsupported facts.

**Deliverables/acceptance:** `romanian_equivalents.jsonl`, eligible source/method registry, coverage by concept/domain and quality sample. Conform to schema; unmatched concepts reported. Handoff C07.

## C06 — Historical Romanian loanword evidence (3–6h)

**Luna assignment:** Execute C06 only. Required: B03 approved independent Northern lexicon or B06 train-safe lexicon. Own `src/csango_llm/linguistics/modern/loanwords.py`, `tests/test_c06_loanwords.py`.

**Tasks**
- Select a small high-confidence collection of documented Northern Csángó Romanian loanwords from eligible evidence, with corresponding Romanian etymon/form and sense. Distinguish loanword, likely loanword, code-switch, uncertain and unrelated lookalike.
- Retain source/page/record IDs, settlement, original orthography, confidence and any recorded adapted pronunciation or morphology; use only train-safe material/approved independent sources.
- Describe recurring observable adaptation examples without claiming universal sound laws. Explicitly record exceptions and examples with little/no adaptation. No custom phonology or morphology engine, no mass comparative dialect research.
- If evidence insufficient, publish empty/limited list plus limitations so C07 can prefer transparent unmodified-borrowing proposals or defer unsupported terms.

**Deliverables/acceptance:** `loanword_evidence.jsonl`, evidence audit and examples within allowed rights. Each accepted historical claim traceable; no fabricated linguistic rules. Handoff C07.

## C07 — Generate modern Csángó candidates (4–8h)

**Luna assignment:** Execute C07 only. Required C04/C05. C06 and B06 are preferred evidence inputs: if unavailable, produce only low-confidence clearly hypothetical candidates or skip; C03 optional. Own `src/csango_llm/linguistics/modern/candidates.py`, `tests/test_c07_candidates.py`.

**Tasks**
- Join concept IDs, Romanian equivalents and train-safe attested equivalents. Prefer attested Northern terms if available; otherwise propose Romanian-derived borrowing, inherited paraphrase or productive composition with rationale. Avoid forcing Romanian loans for every concept.
- Use a deterministic template/limited approved LLM batch with attested training-only examples from C06/B06; record generator/prompt version, evidence, proposed form, alternative variants, confidence and origin category. For missing evidence mark low confidence or unresolved, never invent historical attestation.
- Include a minimal indication of how Hungarian suffixes may attach in context as a hypothesis; actual sentence inflections handled by D04/D05. No generalized custom morphology. Add etymological hints only if C03 available.
- Deduplicate and validate sense, Unicode, flags, evidence references, avoid obvious Romanian-only target passages, preserve candidate alternatives. Cap to 200–500 concepts and stop on deadline.

**Deliverables/acceptance:** `modern_candidates.jsonl`, provenance and generation receipt, candidate coverage and uncertainty summary. Distinct attested versus proposed labels, no unsupported native-acceptance claim. Handoff C08.

## C08 — Modern lexicon quality gate and release (3–4h)

**Luna assignment:** Execute C08 only. Required C07 accepted records and upstream evidence. Own `src/csango_llm/linguistics/modern/validate.py`, `tests/test_c08_validate.py`, lexicon release manifest.

**Tasks**
- Validate rights, schema, source sense, evidence link and origin status, candidate uniqueness, domain balance, explicit uncertainty and spelling. Reject unsupported claims, unresolved forms or obvious semantic mismatches; keep rejected reasons.
- Review a small stratified sample (e.g. 30 concepts), report review limitations and disagreement; without linguist/native reviewer, don't certify authenticity.
- Define accepted-for-synthetic-generation policy (attested and plausible proposed with label; uncertain unresolved excluded from automatic insertion). Track human-reviewed vs automatically screened status. Separate confirmed reference from hypothetical modern alternatives.
- Release versioned lexicon and manifest; record accepted concept/domain counts and rights. Provide a smaller validated subset early if needed by D04/D05.

**Deliverables/acceptance:** `modern_lexicon.jsonl`, `modern_lexicon_manifest.json`, candidate rejection report and sample audit. Handoff D04/D05; optional etymology never blocks release.

---

# PHASE D — SYNTHETIC AUGMENTATION

## D01 — Synthetic generation framework (4–6h)

**Luna assignment:** Execute D01 only. Required A02; no real corpus required. Own `src/csango_llm/augmentation/framework/`, `tests/test_d01_framework.py`.

**Tasks**
- Implement a small CLI/library for reading train-safe sentence/lexicon inputs and producing schema-valid paired examples with deterministic seeds, per-method configs, parent IDs, generation method/version, modern concept IDs, lineage and provisional quality status.
- Expose three plug-in hooks with clear I/O: attested substitutions D03, modern substitutions D04, new modern-domain examples D05. Implement shared batching, attempt limit, local/optional authorized LLM interface, cached responses and resume. No provider assumptions or real external calls by default.
- Allow target counts, domain quotas, max candidate attempts, source-version/hash checks and generation budgets. Separate fixtures, synthetic candidates, accepted data and rejection logs. Do not mix held-out records or unapproved data.
- Validate tiny fixture pipeline; test deterministic seeds, interrupted resume, invalid model output and adapter interface. Document how separate agents can create generators without editing framework.

**Deliverables/acceptance:** Reusable generation framework, contracts and smoke command producing labeled synthetic fixture output; no actual large generation. Handoff D03/D04/D05.

## D02 — Authentic sentence template extraction (2–4h)

**Luna assignment:** Execute D02 only. Required B08 TRAIN release; A02. Own `src/csango_llm/augmentation/templates.py`, `tests/test_d02_templates.py`.

**Tasks**
- Use only authentic_train.jsonl and approved rights. Derive a bounded collection of reusable paired structures from complete utterances; align eligible lexical slots in HU/Csángó using token annotations/lexicon when available.
- Tag slot part of speech, sense, inflection/suffix context, number, domain, semantic restrictions and template provenance. Mark cases without reliable alignment unusable; do not strip/replace random tokens.
- Preserve parent IDs and stable template ID; keep intact source/target fragments where permitted and exclude interviewer/unclear/duplicate templates. Balance groups and common linguistic contexts to avoid overusing one speaker.
- Provide small sample and counts by slot type/template/domain; tests for alignment, train-only enforcement and no mutation of authentic records.

**Deliverables/acceptance:** `sentence_templates.jsonl`, manifest and coverage report; all parents in frozen train release. Handoff D03/D04.

## D03 — Attested vocabulary substitution stream (4–8h)

**Luna assignment:** Execute D03 only. Required D01, D02, B06 train-safe lexicon; D06 interface for validation. Own `src/csango_llm/augmentation/generators/attested.py`, `tests/test_d03_attested.py`.

**Tasks**
- Generate paired sentence variants by substituting attested HU↔Csángó lexical alternatives into aligned slots. Respect sense, part of speech, semantic context, suffix/agreement and plausible speech acts; regenerate only affected fragments as needed.
- Prefer deterministic substitution for safe forms, use bounded authorized LLM assistance for complex agreement when available. Skip incompatible/uncertain transformations. Do not infer unattested inflections as historical facts.
- Keep source/target meaning aligned, preserve template lineage, exact vocabulary evidence, method and version. Label whole output synthetic even if all words attested; label invented forms separately.
- Pilot a few hundred candidates; inspect a sample, fix obvious problems, then generate a bounded quota (suggested 2–4k accepted, dependent on quality/overall target). Cap near-duplicates and repeated parent use. Pass through D06 filter once available.

**Deliverables/acceptance:** `synthetic_attested_candidates.jsonl` (and filtered results if D06 ready), generation counts, rejection and sample review. Deterministic/reproducible config, no eval parents, all examples synthetic. Handoff D07.

## D04 — Modern vocabulary substitution stream (4–8h)

**Luna assignment:** Execute D04 only. Required D01/D02/C08; consume D06 validator interface. Own `src/csango_llm/augmentation/generators/modern_substitution.py`, `tests/test_d04_modern_substitution.py`.

**Tasks**
- Select compatible modern concepts from C08 and replace aligned slots in authentic training templates; e.g., credible technology/health/work contexts rather than arbitrary noun swaps. Adapt local sentence fragments for meaning and Hungarian-style grammatical context; avoid nonsensical rural-to-tech swaps.
- Keep standard Hungarian source natural, target dialect scaffold intact where plausible, modern loan/paraphrase status explicitly proposed or attested. Preserve candidate ID, Romanian evidence, template parent and generation version; uncertainty at term and sentence level.
- Use small local/template generation first; owner-approved external LLM only if rights and budget permit. Require controlled JSON output and deterministic caching. Reject unresolvable suffix/agreement or semantics rather than mass hallucination.
- Pilot a few hundred; inspect modern concept coverage, novelty, sample quality and duplicates. Suggested 2–5k accepted, contingent on total budget/quality. Cap examples per concept/template; send to D06.

**Deliverables/acceptance:** `synthetic_modern_substitution_candidates.jsonl`, counts and candidate provenance/quality report; schema-valid, no heldout text, no claim of native attestation. Handoff D07.

## D05 — New modern-domain paired sentence stream (4–8h)

**Luna assignment:** Execute D05 only. Required D01, B08 TRAIN release, C08; C04 concepts and D06 validator as available. Own `src/csango_llm/augmentation/generators/modern_domain.py`, `tests/test_d05_modern_domain.py`.

**Tasks**
- Generate diverse standard-Hungarian inputs in technology, work/business, healthcare, education, transport, urban household and public services; include commands, questions, negation, tense, plural and short dialogue-style statements. Avoid solely recycling rural frames.
- Construct hypothetical Csángó targets from train-only linguistic examples and approved lexicon/candidates; use small local or owner-approved constrained generator, examples and structured output. Standard Hungarian and proposed targets must align semantically. Do not fabricate authentic target provenance.
- Record generation context/training parent IDs, modern concept IDs, generator/prompt version, uncertainty and domain. Prefer plausible short/simple text over long uncertain passages. If no approved generator, use bounded templates and report reduced diversity.
- Pilot sample, check meaning/domain coverage and unnatural patterns; suggested 2–6k accepted conditional on quality, budget and total quota. Avoid repeating a few templates and avoid fabricated dialect assertions. Pass to D06.

**Deliverables/acceptance:** `synthetic_modern_domain_candidates.jsonl`, domain/grammar coverage and sample review, no leakage or false authenticity. Handoff D07; does not depend on D02 templates.

## D06 — Synthetic quality filtering infrastructure (4–6h)

**Luna assignment:** Execute D06 only. Required A02; B07 leakage interface when available. Own `src/csango_llm/augmentation/quality/`, `tests/test_d06_quality.py`.

**Tasks**
- Build reusable deterministic checks: schema, nonempty pairs, valid lineage/permissions, synthetic label, matching concept IDs and approved lexicon status, length ratio bounds, Unicode, duplicate/near-duplicate detection, train-only parent IDs, forbidden held-out overlap via split steward.
- Add transparent heuristic flags for semantic drift, excessive Romanian-only/standard-Hungarian target copying, implausible suffix/slot conditions and uncertain vocabulary. Do not represent heuristics as linguistic ground truth. Optional approved semantic scorer can be plugged in but is not mandatory or allowed to see held-out references.
- Emit accept/reject/review-needed status with individual reason codes and configurable thresholds. Add balance checks for parent/concept/template frequency and domain coverage. Set conservative default, report acceptance rate.
- Unit-test valid/invalid synthetic fixtures and leakage cases; demonstrate classifier correctly flags fake cases. Actual stream generation not owned here.
- For real runs, use a separate evaluator-held collision checker that returns IDs/reasons/counts only; generators must not receive sealed test content.

**Deliverables/acceptance:** Tested validation CLI/API, reason codes, sample metrics and dedup/leakage checks. Handoff D03–D05/D07. Zero claims of native correctness based solely on automatic filters.

## D07 — Balanced synthetic dataset release (3–6h; Jan 7 gate)

**Luna assignment:** Execute D07 only. Required B08, D06 and available D03/D04/D05 outputs; missing stream can be dropped explicitly after timebox rather than blocking training. Own `src/csango_llm/augmentation/release.py`, `tests/test_d07_release.py`, synthetic release manifest.

**Tasks**
- Combine candidate streams; apply D06, recheck rights and lineage, deduplicate across streams and train set, audit held-out matches using evaluator/steward collision reports. Remove overlaps without exposing sealed text.
- Balance accepted examples across domains, modern/attested origins, parent groups, concepts and template structures; cap synthetic dominance. Retain all authentic train records; configure training sampler mixing or loss/epoch policy so authentic examples remain represented. Do not duplicate validation/test.
- Select a reproducible 5k–15k synthetic target only if accepted quality/compute permits; release smaller high-quality dataset rather than padding. Report counts by method/domain/confidence, rejected reasons and authentic-to-synthetic proportions in rows and tokens.
- Manually inspect stratified sample (e.g. 50–100 across methods, report actual number and reviewer limitations); flag non-validated proposed terms. Generate immutable manifest with source hashes, seed, filters and train mix config. Separate accepted/rejected data and preserve provenance.

**Deliverables/acceptance:** `synthetic_train.jsonl`, `mixed_train.jsonl` or reproducible mix manifest, `augmentation_report.json`, data checksums. No known leakage/unauthorized data; all rows tagged; honestly report missing streams. Handoff E09/G01. Stop by Jan 7 even below target.

---

# PHASE E — EVALUATION AND TRAINING

## E01 — Base model selection and licensing (2–3h)

**Luna assignment:** Execute E01 only. Dependencies none. Own `docs/models/base-model-selection.md` and provisional base model manifest.

**Tasks**
- Verify current official model cards, weights access/license and use/adapter redistribution conditions for a small multilingual instruct model (~4B) and optional smaller fallback. Start with Qwen-family 4B if available; check exact model ID/revision, tokenizer/chat template, context, quantization and Kaggle/CPU inference support. Do not assume Hungarian-specialized models are better.
- Define a brief Hungarian proficiency smoke test using self-authored/dev prompts, not authentic held-out corpus: grammar, meaning and instruction following; measure output and tokenizer length where feasible. If no local compute, document a runnable smoke command and provisional selection; never claim measured ranking.
- Confirm CPU-only local quantized inference feasibility and free GPU training path. Select one model checkpoint for E05/E06/E08/E09, record fallback and change threshold; no multi-model benchmark campaign.
- Record verified license conditions, download/transfer requirements, exact dependency versions where known and human approval blockers.

**Deliverables/acceptance:** `base_model_manifest.json` or equivalent small contract record with exact model/revision, model/license evidence, provisional vs tested status, and smaller fallback. Handoff E05/E06/F03. If smoke test fails, resolve selection using dev-only evidence before final baselines/training.

## E02 — Evaluation runner and metrics (4–8h)

**Luna assignment:** Execute E02 only. Required A02; fixture development can start now. Own `src/csango_llm/evaluation/runner.py`, metrics/adapters interface, `tests/test_e02_eval.py`.

**Tasks**
- Implement provider-independent inference/evaluation runner consuming a dataset manifest/split and model config. Store stable sample IDs, predictions, failures, prompt/config/version, model ID, seed, split hash, latency and denominators; keep real predictions/private text in authorized storage.
- Implement chrF/chrF++ (fixed documented parameters), exact/lexical accuracy on reference-backed tokens where available, semantic preservation assessment (manual rubric and optional authorized judge), simple evidence-backed dialect indicator metrics plus latency. Label heuristics/synthetic references and judge limitations. Do not claim automatic metrics prove authenticity.
- Define error handling and no silent exclusion of timeouts/refusals; separate translation-only output normalization from target mutation. Support per-domain/village and authentic/modern evaluation strata; reproducible aggregates and simple paired resampling/confidence where feasible.
- Implement fixture/dummy provider, command-line run and summary output contract for F04. No live GPT calls or model training. Lock metrics/config in E03 before comparisons; final test path accessible only by authorized evaluator.

**Deliverables/acceptance:** Reproducible runner, metric tests with known expected cases, mock report labeled fixture, dataset hash checks. Handoff E03/E04/E05/E10/F04.

## E03 — Benchmark protocol and frozen datasets (3–4h)

**Luna assignment:** Execute E03 only. Required B08, E02. Own `src/csango_llm/evaluation/benchmark.py`, `docs/evaluation/protocol.md`, `tests/test_e03_benchmark.py`.

**Tasks**
- Verify B08 grouped split manifest, rights, test hash and no duplicate groups; inspect reference source normalization reliability and quality. Keep test sealed; do not send it to model-training agents or optional external services without approval and rights.
- Freeze validation and final test sets, metric definitions, prompts/decoding policy, sample IDs, candidate comparisons, primary metric and success criterion before training. Propose chrF++ paired difference with semantic/lexical error guardrail; report effect size and uncertainty rather than invent a threshold based on results.
- Establish small modern-domain exploratory challenge set separately (standard Hungarian prompts with proposed vocabulary or no authoritative target). Do not use synthetic targets as native gold; report qualitative limitations and review rubric.
- Predefine comparison: exact same base checkpoint, authentic-only when feasible, mixed, GPT baseline when authorized. Model selection and thresholds on validation; final test evaluation once after selection as predeclared. Baselines can run on validation early and sealed final test in E10 only.
- Publish aggregate benchmark counts/strata and manifest; no test reference in training lexicon, prompts, examples or UI before selection.

**Deliverables/acceptance:** `benchmark_manifest.json`, frozen evaluation protocol, isolated split paths and overlap audit. Real dataset feasibility/limitations measured; 100+ test pairs target, disclose smaller/uncertain cases. Handoff E04/E05/E08/E09/E10.

## E04 — GPT baseline measurement (2–4h; conditional on authorized access)

**Luna assignment:** Execute E04 only. Required E03/E02, explicitly approved external processing rights and provider access/budget. Own `src/csango_llm/evaluation/providers/gpt.py`, `tests/test_e04_gpt.py`, GPT run manifest.

**Tasks**
- Implement minimal adapter for owner's authorized GPT route; use exact model ID and reproducible translation instruction, same task/output language as open baseline. No API key in Git, no browser automation of a paid/self-service interface unless explicitly permitted; no assumption that subscription equals API access.
- Estimate request count/cost before running, execute bounded validation batch only when rights/approval exist; preserve prediction, response/error, latency and usage. Never expose held-out target text in prompts; final test only via authorized E10 execution.
- Process outputs through E02 and log failures/uncertainty. If authorized route unavailable, implement fixture adapter and optionally give owner a tiny manual dev evaluation instruction; mark actual GPT baseline BLOCKED, continue other WPs.
- Document provider version, decoding limitations and differences from local inference. No comparison fabricated from general quality.

**Deliverables/acceptance:** Actual `gpt_validation_results.json` + run manifest if permitted and executed; otherwise tested adapter and clean blocker. Final test baseline performed under E10 protocol only. Handoff E10/F04.

## E05 — Open-weight base benchmark (2–4h + runtime)

**Luna assignment:** Execute E05 only. Required E01 exact base, E03/E02. Own `src/csango_llm/evaluation/providers/open_base.py`, `tests/test_e05_open_base.py`.

**Tasks**
- Load the exact base checkpoint using supported CPU quantization or free GPU, respecting license. Implement same translation task prompt/output cleaning and deterministic decoding config compatible with upcoming QLoRA adapter. Record precision/runtime and any quantization difference.
- Run a small validation smoke batch then full agreed validation subset if feasible. Record predictions/errors/latency/throughput and metrics under E02. Do not use final test for tuning.
- Verify model identity, reproducibility and runtime budget. If CPU infeasible, hand off free GPU notebook command; report unexecuted status until actual results. Do not swap model families without E01/coordinator.
- Measure Hungarian task compliance and gross dialect failures rather than asserting base model knows Csángó.

**Deliverables/acceptance:** `base_validation_results.json`, actual predictions/manifest and runtime evidence, schema-valid summary. Handoff E10/E08/E09. Final held-out run E10 only.

## E06 — Reproducible free-GPU QLoRA infrastructure (4–8h)

**Luna assignment:** Execute E06 only. Required A02 and E01 provisional model. No real dataset required. Own `src/csango_llm/training/` shared training framework, `notebooks/qlora_kaggle.ipynb`, `tests/test_e06_training.py`.

**Tasks**
- Implement a minimal repeatable training script/notebook for Kaggle free GPU: environment/version checks, CUDA/device check, base model/revision, transformers/PEFT/bitsandbytes or compatible stack, 4-bit quantization, LoRA configuration, seed, train/validation manifests and adapter export. CPU local development only.
- Use standard instruct/chat template with loss masked to target response where supported, explicit truncation/length diagnostics, dataset format/config and schema/hash validation. Support authentic-only and mixed modes and configurable sampling ratios; no test path accepted for training.
- Set one initial reasonable config (e.g. rank 16/alpha 32, LR around 1e-4, sequence length 512–1024, grad accumulation and conservative batch size), adapt only on smoke/validation constraints. Verify actual runtime compatibility; do not pretend hardware capacity/quota guaranteed.
- Record run seed, exact model/tokenizer, training params, artifact checksums, GPU hours/peak VRAM if available, code/runtime versions and checkpoint/save/resume procedure. Keep artifacts private unless permitted. Provide Kaggle upload/interactivity instructions without handling secrets.
- Include fixture-only formatting tests and tiny dry-run. No live tuning in this WP; E07 owns smoke.

**Deliverables/acceptance:** Tested training data formatter, reproducible CLI/notebook, documented free-GPU workflow and manifest format, CPU-side tests pass. Handoff E07/E08/E09.

## E07 — GPU training smoke test (2–4h timebox)

**Luna assignment:** Execute E07 only. Required E06, E01; actual GPU access for empirical pass. Own `src/csango_llm/training/smoke.py`, `tests/test_e07_smoke.py` and run receipt; coordinate any framework edits with E06.

**Tasks**
- Verify free Kaggle GPU availability/session constraints and user-authorized access. If account interaction unavailable, supply exact run/upload instructions and mark empirical smoke BLOCKED; do not purchase cloud access.
- Run very small training sample (fixture rights-safe or approved train sample) for a few optimizer steps; check tokenizer/target loss mask, finite loss, gradient updates, adapter saving/reloading, deterministic seed and inference output. Fixture training proves pipeline only, not model quality.
- Measure step time, actual VRAM, GPU/runtime, available quota and checkpoint viability; estimate run duration for real dataset based on measured throughput, not guesses. Test resume if practical.
- Adjust only necessary sequence length/batch/accumulation/precision or smaller approved fallback; document changes and coordinate E01 if base changes.

**Deliverables/acceptance:** `training_smoke_manifest.json` with actual environment, finite loss, adapter reload proof, timings/VRAM or explicit blocker. Handoff E08/E09. No full training.

## E08 — Authentic-only QLoRA variant A (GPU-dependent, conditional)

**Luna assignment:** Execute E08 only. Required B08/E03/E06/E07 and actual permitted GPU/runtime. Own authentic run config and `artifacts/runs/variant_a/` only, WP-specific receipt/tests. No changes to shared trainer without E06 coordination.

**Tasks**
- Validate exact base revision, train/validation hashes, rights, split isolation and authentic-only sample lineage. Use only authentic_train, no synthetic rows and no test inputs. Apply fixed initial training config with small bounded run and checkpoint/resume.
- Record actual sample/token counts, effective epochs, LR, seed, GPU/runtime, losses, throughput, VRAM and any interruptions. Evaluate on validation with E02, same prompt/decoding policy as E05. Save adapter and model manifest/checksum.
- If GPU constraints threaten Jan 10, stop or skip this variant to preserve E09 mixed run. Never conflate incomplete checkpoint or fixture smoke with completed variant.

**Deliverables/acceptance:** Variant A adapter (private if required), `variant_a_training_manifest.json`, validation result/run receipt and reload proof. PASS only for actual completed training plus recorded validation; otherwise PARTIAL/SKIPPED with reason. Handoff E10.

## E09 — Mixed-data QLoRA variant B (GPU-dependent, critical)

**Luna assignment:** Execute E09 only. Required D07, B08, E03/E06/E07; E08 optional. Own mixed run config and `artifacts/runs/variant_b/`, receipt/tests. No shared trainer changes uncoordinated.

**Tasks**
- Verify identical base revision, tokenizer, authentic split and allowed synthetic manifest/checksum. Configure explicit authentic/synthetic mix or sampling weighting; retain all authentic train data and avoid overwhelming it. Exclude all validation/test text and audit parent lineage.
- Train one reproducible mixed variant with fixed initial config, same evaluation prompt and comparable budget to A as practical. Record actual sample and token counts by origin, steps/epochs, learning curve, seed/settings, GPU cost/time, interruption/resume and precision. No broad hyperparameter grid.
- Run validation benchmark using E02; compare with base and A only on validation, do not inspect test. Save adapter and verify reload/inference. If free GPU unavailable, use smaller approved fallback with caveat or stop; paid cloud only with owner approval.
- Meet Jan 10 gate; if synthetic quality is poor, use smaller accepted dataset and record real coverage.

**Deliverables/acceptance:** Variant B adapter, `variant_b_training_manifest.json`, validation results, runtime and reload evidence. Actual trained checkpoint mandatory for PASS. Handoff E10/G02.

## E10 — Comparative evaluation and model selection (4–6h + inference)

**Luna assignment:** Execute E10 only. Required E03/E05, completed E09 for intended PoC; E08/E04 optional if genuinely blocked. Own `src/csango_llm/evaluation/compare.py`, `tests/test_e10_compare.py`, comparison and selected-model manifests.

**Tasks**
- Collect actual validation results using identical dataset/prompt/metric versions. Compare base vs A vs B and authorized GPT as available. Select deployment candidate on validation only under E03 protocol, including semantic/lexical guardrails; do not force fine-tuned model to win.
- After selection, run predeclared comparisons on sealed authentic test (base, selected variant, other predeclared completed variants, permitted GPT), once under evaluator control, no tuning afterward. Do not send target reference text to generation/model providers. Report all results, paired improvement and uncertainty/sample sizes, failure rates, subgroup breakdown if supportable, latency/runtime.
- Evaluate modern exploratory prompts separately; assess adequacy/consistency and use of proposed terms, do not claim native accuracy from synthetic references. Document sample inspection, automated metric limitations, possible test normalization error and lack of linguistic experts.
- Release only aggregate publishable comparison and selected model manifest with exact base, adapter/checksum, quantization/runtime, prompt/version, validation decision and limitations. Model outputs/rights-restricted data private.
- If no reliable improvement or no actual training, report target missed; still deliver measured baseline/demo where feasible. Do not hide negative results or choose based on test.

**Deliverables/acceptance:** `comparison_results.json`, `selected_model_manifest.json`, frozen run receipts and concise honest evaluation report. Record if model is not trained/selected base. Unblocks F06/F04/G02/G04. Distinguish metric improvement from proven dialect authenticity.

---

# PHASE F — PRODUCT AND DEPLOYMENT

## F01 — Translator frontend (4–8h)

**Luna assignment:** Execute F01 only. Required A02 inference contract. Own `web/translator/` and frontend-specific tests. F04 owns evaluation dashboard.

**Tasks**
- Build a lightweight, responsive, accessible, original interface for Hungarian input → Northern Csángó output, clear submit/action, loading/error/empty states, copy output, model version and latency. One direction only; no account or elaborate design system.
- Implement contract-based API client with configurable base URL; mock provider for dev explicitly labeled, no mock fallback silently used in production. No claims of native accuracy; concise notice for hypothetical/generated modern terms and historical variation.
- Use fixture/sample examples clearly labeled and rights-safe; avoid exposing sealed benchmark/real speaker material. Handle input size limits, timeout and structured errors. No tracking or personal input storage.
- Test mock flow, narrow viewport and error/clipboard behavior; document local integration endpoint and build command. Do not modify shared dashboard files.

**Deliverables/acceptance:** Working frontend build using mock API, verified responsiveness and basic interaction tests, real API integration deferred to F07. Handoff F07.

## F02 — Inference API and mock provider (4–6h)

**Luna assignment:** Execute F02 only. Required A02. Own `src/csango_llm/api/`, `src/csango_llm/inference/provider.py`, mock provider, `tests/test_f02_api.py`.

**Tasks**
- Implement small FastAPI or existing minimal HTTP stack with /translate, /health and structured error contract. Provider interface exposes model version/status, translate and timing; support explicit fixture mock for development only.
- Validate bounded input, Unicode, response shape, timeouts, max concurrent requests, safe errors and configurable CORS. No external API or secrets required. Do not log request text by default; no user account/database.
- Health and API indicate real/mock model status; production config must fail clearly if real provider absent, not serve canned translations as live. Add configurable model ID if contract allows.
- Provide integration fixture and request examples; unit/integration tests for success, invalid input, timeout, model unavailable and error contract. Document local startup.

**Deliverables/acceptance:** Started local mock service, contract tests and verified curl/example response clearly fixture. Handoff F01/F03/F07.

## F03 — Real inference adapter implementation (4–6h)

**Luna assignment:** Execute F03 only. Required E01 base selection and F02 provider interface; trained adapter not required yet. Own `src/csango_llm/inference/real.py`, runtime helpers and `tests/test_f03_real_adapter.py`.

**Tasks**
- Implement loading exact base checkpoint and optional PEFT adapter from manifest, supported hardware/quantization (free GPU or small CPU-quantized path). Keep runtime/config independent of frontend; lazy/single model load, warmup and bounded max new tokens/context.
- Use same instruction/template/decoding as E02/E03 where applicable; parse response without stripping valid dialect text. Verify checksums/config and clear errors for unavailable/corrupt/mismatched model. No secret or model upload.
- Support optional CPU serving approach only if technically feasible; if quantized export/adapter merging required, verify compatibility and document exact conversion, avoid unapproved redistribution. Do not add a separate serving system.
- Test adapter using fixture or tiny safe mock and actual base smoke if access allows; report actual load/inference latency and memory where measured. Preserve interface contract and real-model identity.

**Deliverables/acceptance:** Reusable real provider implementation, tested interface, real smoke evidence or explicit runtime blocker. Handoff F06.

## F04 — Evaluation results dashboard (3–6h)

**Luna assignment:** Execute F04 only. Required A02 evaluation contract. Own `web/evaluation/` (or agreed isolated component), dashboard tests.

**Tasks**
- Create compact model-comparison view for base, authentic-only, mixed and GPT where measured; show primary score/delta, semantic/lexical checks, latency, benchmark N/version, train/synthetic dataset counts and measurement status. Separate authentic and exploratory modern results.
- Load only publishable aggregate summary contract; handle missing/unrun models, failed runs, zero denominators and negative improvements. No invented measurements or default fabricated rankings. Mark fixture mode visibly; production displays actual results or explicit unavailable.
- Add concise methodological and authenticity limitations; no confidential sample text/metadata or test references. Prefer simple tables/one chart, mobile readable.
- Test fixture/empty/error cases and render, document data file path/config. Start before real metrics and do not implement ML scoring.

**Deliverables/acceptance:** Responsive dashboard builds/renders with labeled mock, schema-valid summary adapter and tests. Handoff F07 after E10 aggregate export.

## F05 — Hosting feasibility and deployment infrastructure (3–6h)

**Luna assignment:** Execute F05 only. Dependencies none; E01 provisional model details useful. Own `deploy/`, `docs/deployment/feasibility.md`, deployment-specific config only. A01 owns CI; coordinate additions.

**Tasks**
- Check current official free-tier options and terms for a static frontend (e.g. GitHub Pages) plus real inference (free CPU space/host, permitted GPU/runtime or local), actual RAM/storage/timeout/cold-start/network limits, account requirements and model license/data rights. Never assume Kaggle notebooks are public always-on serving.
- Estimate model memory/disk requirements using exact E01 base when available; distinguish measured/desired. Assess feasibility of quantized CPU inference on EliteBook vs hosted free CPU and GPU. Choose simplest real route; paid last only with owner approval.
- Prepare minimal deployment instructions/config: frontend static build, configurable API URL/CORS, inference process/environment, health check, secret handling and public/private artifact access. No proprietary UI cloning or unnecessary orchestration.
- Test a minimal hello/health deployment if authorized and access available; otherwise provide executable local startup and clear account/host blocker. No publish, purchase or external data transfer unapproved.
- Define fallback: local web UI + real inference runnable from repo; optional public static portfolio page with actual aggregate results only, explicitly non-live.

**Deliverables/acceptance:** Decision record with verified limits, primary/free/fallback routes, deploy config and cost assumptions; actual smoke or blocked status. Handoff F07/F06. Decide by Jan 12.

## F06 — Final selected model integration (2–4h)

**Luna assignment:** Execute F06 only. Required E10 selected manifest and F03; F05 hosting decision. Own `src/csango_llm/inference/load_selected.py` or agreed integration module, `tests/test_f06_integration.py`.

**Tasks**
- Verify selected exact base/adapter/checksum, compatible runtime, config, model license and allowed transfer/serving. If selected is base or trained variant missed target, represent that honestly; don't present it as fine-tuned.
- Load adapter/weights on chosen runtime with production mock disabled; ensure API reports exact model ID and mode. Where export/merge/quantization necessary, test a small permitted input against expected checkpoint identity and document transformation/config.
- Run a few new standard-Hungarian sample requests (ordinary and modern) through real provider and API, not test references; measure warm/cold latency and memory where available; record actual output privately or publish only allowed examples.
- Verify error behavior, input cap and resource envelope; provide clear deployment artifact/env setup. If runtime blocked, prepare real local fallback and explicitly report whether model actually loaded.

**Deliverables/acceptance:** `inference_manifest.json`, verified loaded model identity, actual translation smoke receipts and integration tests. No fixture-only PASS. Handoff F07/G04.

## F07 — Deploy and run end-to-end acceptance (4–6h; Jan 12 gate)

**Luna assignment:** Execute F07 only. Required F01/F02/F04/F05/F06; E10 real aggregate summary. Own final deployment composition and `tests/test_f07_e2e.py`. Do not rewrite component code; file issues to owners.

**Tasks**
- Compose translator UI, evaluation dashboard and actual inference API with environment-specific endpoint, CORS, model manifest and publishable metrics. Disable mock in production. Keep restricted data/keys/model files out of public assets.
- With authorization and available free runtime, deploy and verify actual public URL, health/model ID, browser submit → API → real model → output, error/timeout path, and dashboard real metrics. Test 3–5 fresh inputs across traditional/modern contexts; record actual latency and functional screenshots/commands as permitted.
- Verify no endpoint can expose private corpus, credentials or sealed evaluation. Check mobile layout and no false labels. Confirm correct build/version and repeatable redeploy instructions.
- If hosted runtime unavailable by Jan 12, verify local web app with real model end-to-end instead; optional static site clearly says non-live and shows actual benchmark aggregate. If real model unavailable, mark PARTIAL (not working live translator).
- Document costs (actual or clearly estimated), hosting limits/cold start and known failures.

**Deliverables/acceptance:** Actual working URL with real inference, or reproducible local web fallback with actual runtime evidence; verified test receipts and deployment manifest. A static demo alone is not a successful live-model gate. Handoff G04.

---

# PHASE G — AUDIT AND RELEASE

## G01 — Data provenance, rights and leakage audit (2–4h)

**Luna assignment:** Execute G01 only. Required B08/D07 manifests and source receipts; start reviewing incrementally. Own `docs/audits/data.md`, audit script/tests in `src/csango_llm/data/audit.py` and `tests/test_g01_data_audit.py`.

**Tasks**
- Audit each source and allowed action, evidence date, consent/speaker data treatment, retention, derivative/weight/publication permissions and external processing. Trace sampled records and all source IDs from raw to train/synthetic release; quarantine any invalid/unknown rights.
- Confirm actual train/validation/test checksums, group and repeated/near duplicate audit, train-only lexicon/template parents, proposed vs attested statuses, mixture and generator versions. Check protected files/secrets are not tracked/public.
- Verify release counts and source/domain distributions; compare manifest to real artifacts, report rejected/blocked data and gaps. No attempt to release prohibited text; permissions and scientific claims kept distinct.
- Output explicit PASS/BLOCK per data artifact and action; if critical issue, require fix/rebuild before training/release and notify coordinator. Audit alone doesn't cure prior training contamination; model may need retraining or exclusion.

**Deliverables/acceptance:** `data_audit.json` plus concise evidence-linked report, actionable defects and verified counts. No unauthorized/known-leaked data in released model claims. Handoff G04.

## G02 — Training and evaluation reproducibility audit (2–4h)

**Luna assignment:** Execute G02 only. Required E10, training manifests E08/E09 as available and E03 protocol. Own `docs/audits/ml.md`, verification helper and `tests/test_g02_reproducibility.py`.

**Tasks**
- Check exact base model/revision, adapter checksums, code commit/config, prompt, dataset/split hashes, seed, dependency/runtime versions, precision, GPU/time and actual training logs. Confirm actual run vs fixture and reloadability; do not require costly full retraining.
- Re-run small allowed inference/metric calculation or verify stored prediction aggregation; reconcile comparison report with raw authorized results, metric denominators/errors, model selection on validation and sealed final-test protocol. Record reproducibility limits (nondeterministic kernels, hardware variance).
- Confirm missing GPT/authentic-only results and non-improvement explicitly labeled, no unsupported native-performance or synthetic-reference claims. Check model license/adapter sharing conditions and inference identity against F06.
- Flag mismatches and specific remedial requests; no hyperparameter changes, retraining or expensive benchmark repetition under audit scope.

**Deliverables/acceptance:** `ml_audit.json` + evidence and executed verification; reproducibility findings and release blocker(s) if unresolved. Handoff G04.

## G03 — Technical documentation and portfolio evidence (3–4h)

**Luna assignment:** Execute G03 only. Required A01; consume actual receipts incrementally, finish after E10/F07. Own `docs/architecture.md`, `docs/poc-report.md`, short model/data card(s); coordinate README link with A01.

**Tasks**
- Document actual product objective, architecture/dataflow, dataset source eligibility, settlement scope, authentic/synthetic pipelines, etymology if actually delivered, modern Romanian-derived vocabulary uncertainty, grouped split and evaluation methodology.
- Give exact real setup/data/train/eval/inference commands, CPU/GPU/free-tier strategy, versioned artifacts, run outcomes, measured counts/metrics/latency/cost and reproducibility instructions. Mark blocked/skipped/non-improved results rather than filling gaps with estimates presented as facts.
- Prepare a concise portfolio narrative for technical AI product management/engineering: problem, scope trade-offs, experiment design, evidence, user experience, limitations and next work. Include one simple diagram. No funding work or academic publication.
- Ensure no restricted corpus examples, confidential speaker identifiers, credentials or test leakage in public documentation. Verify links and commands on actual repository/artifact versions.

**Deliverables/acceptance:** Technical report, model/data card and architecture doc with claim-to-receipt traceability. All measurements sourced from real WPs; draft placeholders visibly marked until finalized. Handoff G04.

## G04 — Final acceptance and release (3–4h; Jan 15 hard stop)

**Luna assignment:** Execute G04 only; coordinator owns integration. Required F07, G01/G02/G03 actual receipts; gather all WP statuses, optional omissions explicitly allowed. Own final release notes, integration tests and release manifest; shared edits coordinated with respective owners.

**Tasks**
- Inspect PR/branch state, reconcile artifact/version/checksum/contract compatibility and integrate only owner-authorized changes. Verify clean install, CPU CI, data pipeline reproduction on permitted sample, selected checkpoint reload, evaluation receipt and actual end-to-end UI/API; run targeted integration smoke tests.
- Audit release readiness against gates: permitted authentic data/lineage, independent benchmark, actual QLoRA adapter or explicit training failure, comparative model results, real inference website or verified local web fallback, documentation, rights/secret/test isolation. Distinguish PoC coverage from scientifically validated language preservation.
- Produce exact PASS/PARTIAL/BLOCKED/SKIPPED per WP and goal. Report target vs actual authentic/synthetic counts, held-out size, comparative scores/deltas and latency, GPU time and cost, hosting mode/URL if real, critical defects and known limitations.
- Fix only release-blocking integration defects within time, coordinate owners. No feature additions after Jan 7, no expensive retraining, no new architecture.
- Prepare v0.1.0-poc release notes/tag and real artifacts only where permitted; create/merge/tag/publish only with explicit owner authorization. If no actual release permission, provide reviewed release candidate, exact commands and owner decision. Stop Jan 15 even if incomplete.

**Deliverables/acceptance:** `release_manifest.json`, verified commands/test outcomes, release candidate or authorized tag, concise measured portfolio report. No false success: if core training/deployment/evaluation missing, mark target missed and describe usable subset. Deadline fixed.

---

## Coordinator acceptance template (use for each returned WP)

- WP ID / status / owner chat / branch / PR or commit:
- Required dependencies and artifact versions actually consumed:
- Produced artifacts and checksums, real vs fixture:
- Rights and data sensitivity/status:
- Exact validation command(s), pass/fail, measured statistics:
- Acceptance criteria met vs unmet, actual time/cost:
- Blocker/decision (if any), next now-ready WPs:
- Merge/approval state:

## Scope corrections relative to original roadmap

1. B07 is implemented early and applied before B05/B06 release; no corpus-derived dictionary, template or synthetic generator gets held-out source records. Validation selects models; sealed final test is evaluated once by E10. This is necessary for credible improvement claims.
2. C01–C03 are optional and cannot delay C04–C08/D04/D05. B03 historical data research starts while MoMa investigation runs.
3. D03/D04/D05 are independent generation streams, with D06 prepared in parallel. D07 may drop a blocked stream rather than delay training. Volumes are conditional on quality, rights and compute.
4. E04 GPT baseline requires authorized API/tool access and data-processing rights; no costs assumed. E08 authentic-only variant may be skipped if free GPU quota is scarce. E09 is still critical for a genuine fine-tuning showcase.
5. F05 begins on day one. A static portfolio page is not a live LLM demo; local real-model web UI is the explicit lower-scope fallback. A fully live public site remains the target.
6. All time estimates are planning timeboxes, not proven delivery estimates. Parallel code implementation can move ahead on fixtures, but empirical work can only finish on eligible real inputs and usable hardware. No guarantees regarding MoMa/ÚESz permissions, free GPUs, model performance or hosting availability.
