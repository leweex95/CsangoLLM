# Evaluation dashboard

The static view reads aggregate-only A02 evaluation summaries. The default
`summaries.json` contains no measured runs. The `?fixture=1` view loads
`fixture.json` and visibly labels its simulated measurements.

Run `npm test` in this directory for the renderer and validation tests. Run
`npm run build` to validate and copy the static files into `dist/`. Serve
`dist/` through a local static HTTP server. The build also accepts an output
directory as the first argument to `node build.mjs`.

The envelope has `mode` and `runs`. Each run specifies a role, stratum,
status, A02 `evaluation_summary` or null, and nullable training and synthetic
counts. Roles are base, authentic_only, mixed and gpt. Strata are authentic
and exploratory_modern. A failed or unrun model has a null summary.
Supply only approved publishable aggregates. The view omits model configuration
and free-text limitations. It never accepts prediction or reference rows.

The primary delta requires matching benchmark version, split and denominator
within the same stratum. A zero denominator is unavailable. The score units
follow the evaluator. Automatic scores cannot establish native authenticity.
