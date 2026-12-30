# B05 studio review import

The studio can export a local JSON object containing lexicon, entries, history
and version. Its reviewed status is a UI state and does not establish an
individual translation decision. This bridge requires separate explicit
owner decisions and private evidence. Bulk review status is insufficient.

This path only accepts existing B05 machine-reviewed training drafts in the
same filtered order, with matching candidate IDs and model-facing source text.
It cannot import the separate V1 280 textgenhub proposals directly. Those
lack the required B05 screened draft and model configuration provenance.
The original source, split, and quarantine remain unchanged.

Prepare a private sidecar with schema_version 1.0.0, drafts_sha256,
studio_sha256, config_sha256, reviewer_code owner, review_type owner_studio,
independently_validated false, and entries. Each entry has candidate_id,
ordinal (one-based in the screened draft order), decision (accepted or
corrected), decision_basis individual_human_review, and evidence_ref pointing
to a private record of the actual individual review. Accepted text must match
the original draft after punctuation normalization. Corrected text must differ.
Entries with tags or pending status are rejected. Only a contiguous prefix
of screened drafts is supported. Preserve excluded items for later review.

The owner is responsible for the truth of the evidence. Hashes bind files and
do not establish reviewer identity or independent validation. The pinned
configuration must name the same B04 source manifest and model/runtime hashes.
The existing B05 owner_pairs assembler accepts the resulting review JSON.
B08 still checks source joins, rights, quarantine and source-quality gates.
No output constitutes a training or public release.

Run locally with independently verified hashes and a new output file under
LOCALAPPDATA/CsangoLLM/private-data:

```powershell
python -m csango_llm.data.processing.studio_import --help
```

The command requires paths and SHA-256 pins for drafts, studio, sidecar and
config, plus the B04 source manifest SHA-256. Use the same explicit MoMa
editorial-bracket option as the draft configuration when applicable. Pass the
result to owner_pairs with its exact checksum. Do not commit any private
inputs, evidence or output.
