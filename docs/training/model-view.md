# Reviewed model views

Use `python -m csango_llm.training.guarded_qlora` with the same arguments as
the QLoRA runner for training or validation. It validates the frozen split
manifest and rejects unresolved brackets in model-facing fields before model
loading. The raw evidence remains unchanged. The guard version and checksum
are included in the run identity used for resume checks.

The original QLoRA runner and Kaggle notebook remain unchanged to preserve the
historical E07 smoke evidence. They are intended for the recorded synthetic
smoke workflow. Use the guarded entry point for subsequent data runs.

The owner described MoMa square brackets as frequently containing linguist
additions in the project conversation on 2026-12-30. This does not establish
that every bracket is editorial. B05 must resolve individually reviewed
additions in a separate model view and retain raw text and review evidence.
Unknown, nested, unbalanced or word-internal brackets require review. The
training guard never removes bracketed text itself.

E02 applies the same rejection policy to validation records and predictions.
E03's separate benchmark reader needs the same preflight on source and
reference fields before any model call, with the sealed test gate preserved.
