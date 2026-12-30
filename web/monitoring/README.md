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
