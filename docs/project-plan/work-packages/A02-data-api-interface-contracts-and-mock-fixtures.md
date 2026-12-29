# CsángóLLM — Luna assignment A02

Repository: https://github.com/leweex95/CsangoLLM.

## Shared master instructions

# Shared Luna instructions

GPT-6 Luna: deliver assigned WP as tested code or verifiable research. If blocked, provide useful tested fixture + exact blocker; never claim unrun work.

## Goal
By **Jan 15, 2027**, demonstrate standard Hungarian → Northern Csángó text translation: data engineering, low-resource augmentation, PEFT, evaluation, live web inference. Preserve authentic discourse; explore technology/work/healthcare/education/transport/urban life with explicitly hypothetical vocabulary. Post-PoC: linguist validation, speech, custom grammar/phonology, full historical reconstruction, enterprise infrastructure, multilingual expansion, funding.

## Resources
Local: CPU-only HP EliteBook 850 G7. QLoRA: free Kaggle GPU → other free → paid cloud last. No paid infra/API, account setup or external data transfer without owner approval + rights; ChatGPT ≠ API credits. Paid generation/scoring also needs approval. Sample first; reuse artifacts, checkpoint, stop at timebox. Approved external LLM: cache/version outputs, cap calls/tokens, record costs, exclude sensitive data.

## Repo and work boundaries
- Inspect actual repo, AGENTS.md, branch protection, CI, contracts; assume no data/runtime/credentials/PR/files until verified.
- Public monorepo `leweex95/CsangoLLM` only; no new repo. A01/A02 set layout. Proposed: `src/csango_llm/{data,linguistics,augmentation,evaluation,training,inference,api}/`, `web/`, `contracts/`, `tests/`, `docs/`; follow conventions.
- Branch `wp/<id>-<short-name>`; own assigned paths/tests only. Coordinate changes to other WPs, shared contracts, lockfile, CI, root docs via A01/A02/coordinator. Minimal deps; typed boundaries, deterministic seeds, structured errors, simple CLI.
- Verify prerequisite receipts/schemas/checksums. Missing required input: labeled fixture if useful; report PARTIAL/BLOCKED + missing input. Optional missing: explicit fallback. Never invent records, wait indefinitely or take another WP.
- Keep generated/sensitive/restricted corpus, personal data, secrets, checkpoints and weights out of Git (ignored `artifacts/` or approved private storage). Commit only code, permitted metadata/fixtures, aggregate metrics, non-sensitive manifests. Use pseudonymous group IDs, never speaker identities; raw interviews require permission.
- Collection, storage, LLM processing, training, evaluation, derivative release and redistribution are separate rights. Verify official terms, privacy/consent and permissions; unknown ≠ approved. Never bypass auth/access controls/CAPTCHA/rate limits; obey source limits/public-access terms.

## Sources and dialect integrity
`northern_csango_source_registry.json` (Library `libfile_c03093a1fb8c8191902f728c60d21006`, Dec 27) = unverified leads; recheck primary evidence. Leads: MoMa (https://moma.nytud.hu/, https://corpus.moma.nytud.hu/), Wichmann dictionary (https://www.sgr.fi/fi/items/show/451), permitted historical texts, ÚESz (https://uesz.nytud.hu/).
Core villages: Szabófalva, Kelgyest, Jugán; record labels/dialect evidence. Keep Balusest, Tráján/Újfalu, Ploszkucény and other leads separate until validated. Exclude unrelated dialects, interviewer speech and Romanian-only passages from primary data. Preserve raw/readable forms separately; never modernize attested text.

## Data/provenance
- Group sources by speaker/document/session + cross-source duplicates **before** deterministic train/validation/test split. Keep held-out text out of training lexicons, prompts, templates, augmentation and tuning. Independent dictionaries need rights, provenance, overlap policy.
- Release immutable split IDs + SHA-256. Validation selects settings; evaluator opens final test only at E10 for predeclared baselines. No test tuning, reference leakage or style-based authenticity inference.
- Invented modern terms = `proposed`; generated sentences = `synthetic`, never attested. Retain source evidence, generation recipe/version, parent IDs, confidence, uncertainty. Earliest attestation ≠ coinage date; migration cutoffs are sensitivity scenarios, not proof of absence. LLM output alone cannot establish native acceptance of Romanian borrowings.

## Vuyko Hutsul method
Before synthetic generation, evaluation or LoRA, use Vuyko Mistral:
- Paper: https://aclanthology.org/2025.unlp-1.10/
- Code: https://github.com/woters/vuyko-hutsul
Transfer method only: authentic parallel pairs + dialect dictionary; retrieve relevant examples/input; context-conditioned synthetic pairs; alignment/quality filters; LoRA; compare same untuned base via chrF++/TER (BLEU optional). Scale reported (9,852 pairs, 7,320 entries, 52,142 synthetic, 7B) is not target/guarantee. No data/code, GPT-4o or Ukrainian NLP reuse; paid calls/embeddings need approval. Optional free local BM25/TF-IDF; pilot retrieval vs none before scaling. Metrics/LLM judges ≠ native authenticity.

## Model/evaluation
Start with one provisional 4B multilingual instruct model; Qwen only if license/runtime + Hungarian smoke test pass. Same base checkpoint/prompt per variant; no family sweep/broad tuning. Select on validation; test best model + predeclared comparisons only. Report actual results incl. failure/non-improvement. Synthetic-only modern eval is exploratory, not linguistic ground truth.

## Verification/release
Run focused tests + relevant lint/type checks for owned scope, then CI. Prefer permitted real-data smoke tests; never mix fixtures into genuine releases. Report commands/results, limitations, live vs unrun. Never fabricate metrics/counts/evidence.
No merge, publication, spend, permission request signature, branch-protection change or model release without owner authorization. Prepare reviewable commit/PR when allowed; no duplicate PR. Without Git, return deliverable + integration steps.

## Handoff/stop
Receipt `docs/work-packages/<ID>.md` or equivalent: `PASS | PARTIAL | BLOCKED | SKIPPED`; real branch/commit/PR; artifact paths/schema; real-data hashes/counts; rights/limits; checks/results; runtime/cost if relevant; issues; next ready WPs. Fixtures may pass infrastructure, never real acquisition/training/deployment.
Start with WP ID/status, evidence, paths, tests, handoff; no roadmap recap. Stop at acceptance/timebox; ask only about blockers without fallback.

## Agent/token cost
- One coordinator + **≤3 active implementation chats**; start independent ready WPs, reuse after acceptance. No nested/extra chats unless owner asks and time saved exceeds context/review cost.
- Persistent chat: master once, then next WP only; fresh chat: standalone WP. Don't repeat roadmap, unchanged files or outputs.
- One objective per turn. Read assigned WP, dependencies, instructions + needed code; search narrowly, no full-repo scan without cause.
- Before paid model/API, GPU, external service or broad data op, estimate calls/tokens/cost; approval required for spend/transfer.
- Max 2 retries/op and 3 diagnostic cycles/failure; retry with new evidence. Stop at acceptance/timebox; report blockers, don't expand scope.
- Focus tests; broaden only for shared contract/dependency/integration changes or CI.
- No speculative deps, dashboards, agent frameworks, automation or abstractions; prefer measured results + concise handoffs.



## A02 — Data/API interface contracts and mock fixtures (2–3h)

Dependencies: none; coordinate paths with A01. Own `contracts/`, `tests/fixtures/contracts/`, `tests/test_a02_contracts.py` and schema documentation.

**Tasks**
- Establish contract v1 with small JSON Schema or typed-Pydantic models for: source registry and rights, raw transcript records including annotations and segment boundaries, raw lexicon, split assignment, sentence pairs, attested lexicon, etymology, modern lexicon, synthetic pairs, benchmark/model-run manifest, evaluation record/summary and inference API.
- Required common metadata: stable record ID, schema version, source ID/locator, lineage, source rights reference, language/dialect/settlement when applicable, provenance type, grouping IDs, quality status. Preserve unknown fields explicitly; normalize Unicode without removing phonetic distinctions. Define source-level rights actions (collect, store, train, evaluate, external process, distribute data, distribute derivatives/weights) and values allowed/blocked/unknown with evidence date.
- Sentence schema: `id, hu, cs_raw, cs_text, target_origin, source_origin, source_id, document_group, speaker_group, split, confidence, normalization_version`; synthetic variant adds generation_method, parent_ids, generator_version, modern_concept_ids. Lexicon includes aligned forms, lemma/gloss, evidence IDs, settlement, attested/proposed distinction. Etymology stores date bounds, uncertain/date type, evidence, never assumed historical presence.
- Freeze inference contract: POST /translate with text + optional model selection; response translation, model ID/version, latency_ms, notice/limitation; structured health/error; no source text logging by default. Evaluation summary includes dataset split/version, model config, per-metric denominators, scores, latency and limitations.
- Define file naming (`artifacts/<dataset_version>/...`), manifest with schema version, checksums, lineage, counts and split policy. Add tiny deliberately artificial fixtures for each boundary and examples of invalid input. Document change-control and compatibility.

**Deliverables/acceptance:** Versioned shared schemas, mock fixtures, contract validators, test cases and a producer-consumer interface table. All valid fixtures pass and invalid cases fail; explicit contract checksum/version; no genuine-looking fake data. Unblocks B03/B04/B07/C04/D01/D06/E02/E06/F01/F02/F04 and all parallel implementations.
