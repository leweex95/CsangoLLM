# Champion validation evidence

The local saved-prediction rescore used 42 weak validation pairs in one connected
group. The uploaded validation text and order matched the frozen release.
The upload checksums, report checksums and ten adapter files per candidate
were verified. No sealed test payload was opened.

| Model | Mean sentence chrF++ | Matched base | Matched delta | Failures |
|---|---:|---:|---:|---:|
| Qwen3-1.7B | 30.043 | 26.357 | +3.686 | 0 |
| Qwen3-4B-Instruct-2507 | 26.730 | unavailable | unavailable | 0 |

The 4B score is 0.373 above the 1.7B base score, which does not isolate
the effect of 4B adaptation. The saved 4B run used GPU NF4 inference.
This CPU-only host has no compatible CUDA runtime for a matched NF4
comparison. A CPU result would require re-evaluating both 4B variants
under the same protocol and labeling the runtime change.

The grouped uncertainty interval is unavailable with one group. Retain the
unadapted baseline and leave the champion unchanged. These weak labels do
not establish linguistic accuracy.

## Reproduction

Run the following command within the authorized local environment. Supply
the private snapshot, uploaded dataset directory and saved run directories.
Keep the output in private storage or ignored artifacts.

~~~powershell
python -m csango_llm.selection.rescore_saved --snapshot <snapshot> --uploaded <upload> --run qwen17=<run17> --run qwen4=<run4> --output <new-report>
~~~

The rescore took 1.18 seconds in the recorded local run. Three synthetic
tests and Ruff passed. The command creates a new report and never promotes.

## Additional reference leads

* The [1938 review](https://real-j.mtak.hu/2536/1/BudapestiSzemle_1938_249.pdf)
  describes Northern Cs�ng� connected texts in the 1936 Wichmann edition.
  The existing library scan route remains access-controlled. Scan terms,
  separate contributions and overlap with existing material need review.
* [Heged�s 1952](https://mnytud.arts.unideb.hu/mnyj/1-31/mnyj02.pdf)
  contains conversations and folktales collected among resettled speakers.
  Target-dialect membership, rights and independence remain unverified.
* The [ELTE source catalogue](https://nytud.elte.hu/adatforrasok)
  lists a 2013 Cs�ng� syntax seminar recording and transcript. The listed
  locations require dialect review and reuse permissions remain unverified.
* Further MoMa interviews require documented collection, storage and
  evaluation rights. Existing permissions for the private weak release do
  not establish rights for additional interviews.

No new reference group was approved or added. Before a versioned extension,
verify action-specific permissions, speaker/document/session grouping and
exact and near overlap against frozen train, validation and quarantine
metadata. Use the custodian's sealed fingerprints for test collision checks.
Reject unresolved overlaps and preserve every frozen assignment.
