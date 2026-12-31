# Model card — provisional research configuration

## Intended use

The project evaluates a Hungarian-to-Northern-Csángó proof of concept. It is not a validated translation service. Human linguistic review is required for substantive use.

## Base and adaptation

[E01](work-packages/E01.md) identifies the provisional Qwen3 4B Instruct checkpoint and pinned revision in the [model manifest](models/base_model_manifest.json). The [development benchmark](models/hu-benchmark-results.md) reports 22/30 reviewed accuracy for the 4B model, 7/30 for 1.7B and 0/30 for the Csermely comparison. The full gate failed. These Hungarian checks do not measure Csángó translation.

[E06](work-packages/E06.md) defines QLoRA configuration and target masking. [E07](work-packages/E07.md) records a two-step synthetic T4 smoke with finite losses, adapter update and reload. The runner took 79.273 seconds including loading and reload. This establishes pipeline operation for the fixture only. No authentic or mixed-data trained adapter is selected here.

## Evaluation and limitations

[E02](work-packages/E02.md) implements chrF++, TER, exact match and lexical F1 on validation, with explicit failure counts and manual semantic review hooks. Real paired evaluation remains gated on B08/E03 and rights. Report negative results and uncertainties. Automatic metrics cannot establish dialect authenticity.

The [F05 feasibility record](deployment/feasibility.md) reports a local quantized CPU experiment. GGUF lineage to the exact training checkpoint remains unverified. No weights or adapters are distributed by this repository.

## Private paired diagnostic

Qwen3-1.7B and Qwen3-4B-Instruct-2507 adapters were trained on 271 weak pairs.
On 42 validation pairs, mean sentence chrF++ was 30.0427 and 26.7297.
The matched 1.7B base scored 26.3570, giving +3.6858. The historical 4B
delta of +0.3728 used the 1.7B base and cannot isolate 4B adaptation.
Both candidates had zero failed predictions.

The [G02 audit](audits/g02-kaggle-diagnostics.md) verifies saved receipts and
hashes. The pinned 4B base is unavailable locally for a matched comparison.
One connected validation group prevented estimation of the grouped interval.
[H04 evidence](evaluation/champion-validation-evidence.md) records the decision
to retain the champion. No adapter was activated. The sealed test was not
used for selection. E10 formal evaluation and F07 release acceptance remain
pending. These weak-label scores do not establish native linguistic quality.
