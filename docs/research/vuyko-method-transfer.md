# Vuyko method transfer to CsángóLLM

## Evidence and limits

Kyslyi, Maksymiuk and Pysmennyi (2025), [Vuyko Mistral](https://aclanthology.org/2025.unlp-1.10.pdf), §§3–5, report 9,852 Hutsul–Ukrainian pairs, 7,320 lexical mappings and 52,142 filtered synthetic pairs. Their held-out evaluation uses 1,900 manually translated pairs. They compare LoRA models trained on manual data with models trained on mixed data and a prompted GPT-4o baseline. Table 2 reports Mistral manual+synthetic chrF++ 81.89 and TER 22.90 versus manual-only 75.65 and 28.62. The LLaMA dialect rating falls slightly with synthetic data. These are Hutsul results, with GPT-4o ratings and no human annotators for the evaluation. The paper's description of the GPT baseline varies between abstract and §5.2, which describes contextual prompting. The study does not establish Csángó performance or native acceptance.

The paper's §3.3 uses retrieved examples, language-specific rules and GPT-4o generation with paid embeddings. Its similarity and alignment filters are heuristic. The published thresholds are not validated for Hungarian–Csángó.

The [public implementation](https://github.com/woters/vuyko-hutsul) was inspected for method boundaries. [Index creation](https://github.com/woters/vuyko-hutsul/blob/main/RAG/create_rag.py) reads JSON and uses OpenAI embeddings and FAISS. [Generation](https://github.com/woters/vuyko-hutsul/blob/main/RAG/generate_data.py) uses a CSV dictionary, language-specific spaCy/pymorphy2 processing, GPT-4o and token accounting. The [Mistral notebook](https://github.com/woters/vuyko-hutsul/blob/main/finetune/Mistral.ipynb) loads JSON splits and uses PEFT LoRA and Transformers training. [Automatic evaluation](https://github.com/woters/vuyko-hutsul/blob/main/eval/eval.py) uses SacreBLEU metrics; [judge evaluation](https://github.com/woters/vuyko-hutsul/blob/main/eval/eval_llm.py) calls OpenAI. These dependencies and linguistic rules do not transfer directly. No code, prompts, datasets or weights are reused. Public availability grants no rights to our sources.

## Transfer decisions

| Component | Principle and local adaptation | Decision, cost and acceptance |
| --- | --- | --- |
| Parallel data and dictionary (§3.1–3.2) | Preserve reviewed Northern targets, separate Hungarian origin, village, rights and provenance. Use train-safe lexicon only. | Adopt with B07 isolation and B08 release checks. Require action-specific rights and target integrity. |
| Retrieval (§3.3) | Retrieve relevant train examples and lexical evidence for each input using local lexical ranking. | Simplify to token overlap or TF-IDF. No paid embeddings. Require evidence IDs and train-only checks. |
| Generation (§3.3) | Contextual paired variants, explicitly synthetic, with proposed modern terms marked separately. | Simplify to bounded deterministic templates and optional approved local generation. Require lineage, fixed seed and output validation. |
| Filtering (§3.3) | Check alignment, meaning, morphology, duplicates and unsupported spans against available evidence. | Adopt conservative screens and review flags. Calibrate on reviewed train/dev examples; reject unresolved cases. No automatic authenticity claims. |
| Adaptation (§4) | Compare authentic-only and mixed LoRA to the identical untuned base. Use E01's pinned provisional model, E06 QLoRA and E07 smoke gate. | Adopt one free GPU at a time, subject to quota and rights. Record actual runtime, revisions and adapter checksums. |
| Evaluation (§5) | Use chrF++ and TER with paired uncertainty, semantic review and separate modern exploratory prompts. | Adopt E02/E03/E10 gates. BLEU optional. LLM judge only with explicit authorization and capped spend. Native review remains necessary. |

## Bounded retrieval pilot

After approved train data and a reviewed lexicon exist, select up to 50 distinct train-safe source inputs across available groups and domains with a fixed seed. Use the same generator, settings and inputs for two arms, with up to three retrieved examples and lexical matches in one arm and none in the other. Exclude the input's own parent group and duplicates from retrieval. Log evidence IDs, method and version. Keep validation/test text out of retrieval and generation.

Apply the same D06 screens to both arms. Compare acceptance, rejection reasons, unsupported spans, duplicate rates and a blinded bilingual review of a stratified sample where authorized. Record sample sizes and uncertainty. Stop if leakage, rights failure or material meaning drift occurs. Scale only when quality evidence supports retrieval within the budget. If data or review is too small, report inconclusive and use a conservative non-retrieval baseline or skip generation. No external calls are required.

## Audit of existing assignments

D01 already requires train-only retrieval, lineage, bounded attempts and ablation support. D03–D05 already specify evidence-grounded generation and bounded pilots. D06 provides heuristic checks and a separate collision steward; D07 preserves balance, provenance and ablation limits. E02 specifies primary chrF++/TER and opt-in judged evaluation. E06 specifies QLoRA with pinned model and smoke checks, E09 preserves mixed-data lineage, and E10 limits retrieval claims to supported ablations and protects final test selection. These adaptations are feasible as fixture-first infrastructure and conditional on real rights, review and free compute. No prompt edits are necessary. In D01's implementation explicitly exclude the query's parent group in the pilot, and in D06 treat similarity thresholds as provisional until calibrated on reviewed examples. Preserve the existing gates.
