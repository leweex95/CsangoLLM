# CsángóLLM — Luna assignment A03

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



## A03 — Vuyko method-transfer review (timebox: 3 hours)

**Dependencies:** None. Complete before D01's generation design is accepted; other WPs may continue fixture work.
**Own:** `docs/research/vuyko-method-transfer.md` and this WP receipt only.

### Tasks
- Read the Vuyko Mistral paper and inspect relevant public code: https://aclanthology.org/2025.unlp-1.10/ and https://github.com/woters/vuyko-hutsul. Treat it as a methodological precedent, not proof the same pipeline works unchanged for Csángó.
- Extract the portable workflow: authentic parallel examples + dictionary; retrieve relevant examples per input; contextual synthetic generation; alignment/quality filtering; LoRA; base-vs-finetuned evaluation. Record what the authors measured and what was not validated by human speakers.
- Inspect implementation enough to identify language-specific components, paid/provider dependencies, data formats, training assumptions and evaluation limits. Do not copy code, data, prompts, model weights, or licensing assumptions into CsángóLLM.
- Produce a compact transfer matrix: Vuyko component; reusable principle; Csángó adaptation; PoC decision (adopt/simplify/defer); cost and rights implications; acceptance test.
- Recommend the smallest local retrieval baseline for our corpus (BM25/TF-IDF or direct lexical lookup). Define a bounded retrieval-vs-no-retrieval pilot using train-safe examples. Do not introduce paid embeddings, paid GPT generation, or a full vector database.
- Specify adapted synthetic filtering checks and evaluation: chrF++ and TER primary; BLEU optional; LLM judge only with explicit approval and a capped budget. State that automatic and LLM-judge scores cannot establish dialect authenticity without human linguistic validation.
- Audit the existing Vuyko-related updates already present in D01, D03–D07, E02, E06, E09 and E10. Verify they accurately adapt the paper, are feasible, and preserve the cost/leakage constraints. Propose only any essential correction that remains; do not duplicate or expand work.

### Acceptance
- Transfer note supports every adopted idea with paper/repository evidence.
- Distinguishes reported findings from Csángó assumptions.
- Includes a small pilot, stop criteria and fallback if data is too small.
- No paid calls, external data processing, copied dataset/code, or unsupported authenticity claim.
- Return a compact handoff naming the exact prompt/design changes required.
