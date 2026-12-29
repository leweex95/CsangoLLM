# Model card — provisional research configuration

## Intended use

The project evaluates a Hungarian-to-Northern-Csángó proof of concept. It is not a validated translation service. Human linguistic review is required for substantive use.

## Base and adaptation

[E01](work-packages/E01.md) identifies the provisional Qwen3 4B Instruct checkpoint and pinned revision in the [model manifest](models/base_model_manifest.json). The [development benchmark](models/hu-benchmark-results.md) reports 22/30 reviewed accuracy for the 4B model, 7/30 for 1.7B and 0/30 for the Csermely comparison. The full gate failed. These Hungarian checks do not measure Csángó translation.

[E06](work-packages/E06.md) defines QLoRA configuration and target masking. [E07](work-packages/E07.md) records a two-step synthetic T4 smoke with finite losses, adapter update and reload. The runner took 79.273 seconds including loading and reload. This establishes pipeline operation for the fixture only. No authentic or mixed-data trained adapter is selected here.

## Evaluation and limitations

[E02](work-packages/E02.md) implements chrF++, TER, exact match and lexical F1 on validation, with explicit failure counts and manual semantic review hooks. Real paired evaluation remains gated on B08/E03 and rights. Report negative results and uncertainties. Automatic metrics cannot establish dialect authenticity.

The [F05 feasibility record](deployment/feasibility.md) reports a local quantized CPU experiment. GGUF lineage to the exact training checkpoint remains unverified. No weights or adapters are distributed by this repository.
