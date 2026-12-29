# Local inference API

Start the development fixture from the repository root with `src` on
PYTHONPATH or after installing the project in editable mode.

    python -m csango_llm.api --mock --port 8000 --origin http://localhost:3000

The mock returns a fixed, labeled development response. Without `--mock`
the command starts with an unavailable provider. A real integration constructs
an `inference.provider.Provider`, passes it to `api.service.Service` with
production enabled, and calls `api.server.create_server`.

    curl.exe http://127.0.0.1:8000/health
    curl.exe -H "Content-Type: application/json" -d '{"text":"Szia"}' http://127.0.0.1:8000/translate

The translation response includes `model_id: mock-fixture` and a mock notice.
Clients may supply the active model ID in the optional `model` field.
Requests use the A02 contract and are limited to 5,000 Unicode characters and
64 KiB of JSON. Text must be NFC. Configure browser origins explicitly.
Provider errors return structured JSON. A timed out request retains its
concurrency slot until the provider finishes, which prevents unbounded work.
Request text is excluded from default HTTP logs.

The local server binds to loopback by default. Hosted deployments need their
own transport, access controls and operational review.
