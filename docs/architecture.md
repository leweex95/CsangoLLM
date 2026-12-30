# Architecture

CsángóLLM explores standard Hungarian to Northern Csángó translation. The PoC combines provenance-aware data preparation, optional augmentation, parameter-efficient adaptation and a local inference interface. The full translation quality and deployment gates remain open.

```text
Authorized sources → normalization → grouped split + quarantine
                                  ↓ train only
                         lexicon + retrieval
                                  ↓
                         synthetic candidates → quality screen
                                  ↓ approved releases
                   QLoRA training → validation comparison
                                            ↓ selection
                              inference provider → HTTP API → web
```

## Boundaries

- [B02](work-packages/B02.md) records MoMa acquisition and unresolved linguistic verification. [B03](work-packages/B03.md) records limited historical research. Source access grants no general training or publication rights.
- [B07](work-packages/B07.md) freezes source groups before extraction. Eleven uncertain cross-split endpoints were quarantined. [B04](work-packages/B04.md) preserves raw and readable text separately and records rejected segments.
- [D01](work-packages/D01.md) implements train-only lexical retrieval and bounded generation. [D06](work-packages/D06.md) screens schema, lineage, rights and duplicates. Screening cannot establish native authenticity.
- [E02](work-packages/E02.md) provides validation metrics and a provider interface. [E06](work-packages/E06.md) provides target-masked QLoRA training. [E07](work-packages/E07.md) records a synthetic GPU smoke test.
- [F02](work-packages/F02.md) provides the API and explicit mock provider. [F05](deployment/feasibility.md) documents a separate loopback llama.cpp feasibility route. [F01](../web/translator/README.md) provides the frontend. Final selected-model integration and end-to-end acceptance remain pending.

Contracts are versioned in [A02](../contracts/README.md). Private artifacts and model weights stay outside Git. Only authorized data may enter training or evaluation. Test references remain sealed until predeclared final evaluation.
