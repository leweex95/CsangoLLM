# Evaluation monitor

Static, local-first presentation for aggregate monitoring receipts. The default
history is empty until approved real aggregate results are supplied. Add
`?fixture=1` to view explicitly simulated examples. Never include source,
reference, prediction or private identifiers in published assets.

Run `npm test` and `npm run build` from this directory. Serve the resulting
`dist/` through a local static HTTP server. The optional build argument selects
an output directory. The monitor groups runs by model, dataset version and
validation split and metric set. Test receipts are rejected. It displays the latest receipt's alerts and a quality trend, with
individual run timestamps and sample counts. The monitor does not run models
or open sealed test data.

The receipt format is defined by the monitoring producer. Only aggregate
fields are accepted. Real receipts and their distribution require separate
review before inclusion in public assets.


## Dataset explorer

Open partitions.html from the monitor. Select train, validation or test and
switch between word-length and origin distributions. Only aggregate counts
are accepted. No example text or predictions are supported. The default
partitions.json is null until a locally produced, publication-approved
aggregate receipt is supplied. The ?fixture=1 view uses simulated counts.

The receipt is an object with schema_version "1.0.0", kind "real",
dataset_version (e.g. "v1.0"), manifest_sha256 (64 lowercase hex characters),
generated_at (UTC YYYY-MM-DDTHH:mm:ssZ), isolation ("verified", "failed" or
"unverified"), quarantined (count), and splits. Each of train, validation and
test contains count, origins and lengths. Origins has attested, synthetic,
mixed and unknown counts. Lengths has 1-3, 4-10, 11-25 and 26+ counts.
Both histograms must sum to the partition count. Isolation status must come
from a separate split audit. This UI cannot establish independence itself.
Keep all source text, identifiers, private manifests and sealed test examples
out of these files. Real receipts remain local unless distribution is authorized.
