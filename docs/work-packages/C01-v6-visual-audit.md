# C01 — PARTIAL, v6 visual audit

An assistant visually screened 50 fresh, page-stratified entries from the
authorized local ÚESz H PDF against rendered source pages. This was an
independent pass from the parser author. It is not human or native-speaker
certification. No full extraction was run.

The source SHA-256 was
`48ed6445619a90f53bc59b6586344b522c012c388be0d696e1c2a5ad6e021fbf`.
The v6 parser SHA-256 was
`1763080364b621d410d3d5784f16712dd40e76b5650bbe1b9885e66d9a48a5bd`.
Seed 619307 selected 50 entries after excluding 348 prior entries by
page and heading, including the pilot, earlier samples and v3–v5 audits.
The sorted sample ordinal hash was
`d8323c6d9272bd02e014d7e7ba834cd8ed7a386d4042274ab202665434882912`.
The exclusion hash was
`5f1e052308808d1a95f94abfc93f7485fc27610523a69c7d2bc7b78cd47e4205`.
The local judgment-file SHA-256 was
`01766368906264f09399ff5790ad39cc14c8d5babdcf2f8ab9e12f130fca2a98`.
Cards, judgments and manifests remain in ignored
`artifacts/coordinator-c01-v6-review/`.

## Exact field-group screen

| Field | TP | FP | FN | True absent | Unscorable | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Headword | 47 | 3 | 3 | 0 | 0 | 94.0% | 94.0% |
| Earliest year | 17 | 0 | 12 | 21 | 0 | 100% | 58.6% |
| Attestations | 23 | 15 | 15 | 12 | 0 | 60.5% | 60.5% |
| Origin class | 14 | 0 | 8 | 27 | 1 | 100% | 63.6% |
| Borrowing language | 2 | 0 | 4 | 43 | 1 | 100% | 33.3% |
| Senses | 23 | 14 | 14 | 12 | 1 | 62.2% | 62.2% |
| Semantic development | 0 | 0 | 16 | 33 | 1 | undefined | 0% |
| Cross-references | 18 | 15 | 17 | 14 | 1 | 54.5% | 51.4% |

Wrong groups count as both FP and FN. Missing groups count as FN and
spurious groups as FP. One source card lacked sufficient continuation
evidence for five groups, which were excluded from those denominators.
Attestations were compared as ordered year, form and source groups.
Semantic and origin interpretation is subjective, particularly when the
source offers alternatives. No independent human agreement was measured.
The local render command took 21.34 seconds. No GPU or paid API was used.

## Gate and handoff

The unchanged 95% precision and recall requirement fails. The audit cannot
authorize full extraction. Correct recurring field boundaries, incomplete
attestations, semantic evidence and reference targets before another
fresh holdout. Preserve this sample in the next exclusion set. Obtain
independent linguistic review before making authenticity claims.
