# Experimental matched inference

The 4B comparison uses the exact E01 revision and the saved private paired
adapter. Both variants run again in the same NF4 session with the adapter
disabled for the base pass. Historical predictions are not reused because their
execution identity is not independently attested. No training or promotion is
performed. The frozen test split is never read.

The public base inventory in [qwen4-pinned-inventory.json](../models/qwen4-pinned-inventory.json)
comes from the [pinned Hub revision](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554).
LFS files are checked by SHA-256 and other files by Git blob SHA-1.
Keep the downloaded files and all private inputs and outputs out of Git.

On a free CUDA runtime with the authorized private paired dataset and saved
4B run mounted locally, install the existing Kaggle inference dependencies
(torch, transformers 4.57.3, peft 0.18.0, accelerate and bitsandbytes).
Download the public checkpoint at the pinned revision using the Hugging Face
CLI. No private data is sent to the Hub.

~~~sh
hf download Qwen/Qwen3-4B-Instruct-2507 --revision cdbee75f17c01a7cc42f958dc650907174af0554 --local-dir "$PRIVATE_ROOT/base4"
PYTHONPATH=src python -m csango_llm.selection.matched_qwen4 \
  --base "$PRIVATE_ROOT/base4" --inventory docs/models/qwen4-pinned-inventory.json \
  --run "$PRIVATE_ROOT/qwen4" --data "$PRIVATE_ROOT/upload" \
  --output "$PRIVATE_ROOT/matched4.json"
~~~

The run directory must contain the original selection.json, report.json and
adapter directory. The upload directory contains the original validation.jsonl.
The output includes private generated text. Metrics are mean sentence and
corpus chrF++, paired mean difference, failure counts, latency and peak CUDA
allocation. One connected validation group cannot establish a grouped interval.
Weak labels and this diagnostic cannot authorize promotion.

## Local 1.7B serving

Prepare a private runtime manifest as described in
[real inference](../../src/csango_llm/inference/README.md), using the pinned
fallback revision and the complete verified base and adapter inventories.
Check the adapter hashes against its original training receipt. The runtime
requires CUDA. Use `--model-slot fallback` to select the 1.7B identity.

~~~sh
PYTHONPATH=src python -m csango_llm.inference.serve_adapter \
  --manifest "$PRIVATE_ROOT/runtime.json" --model-slot fallback \
  --origin http://localhost:8080 --port 8000
~~~

Serve the existing built translator at localhost:8080 and point it at
`http://127.0.0.1:8000`. The API health response gives the model version,
which includes the adapter inventory digest. Check it against the prepared
manifest before running the smoke client. Use the actual API server PID.

~~~sh
node deploy/smoke-local-adapter.mjs http://127.0.0.1:8000 "$SERVER_PID" \
  Qwen/Qwen3-1.7B "$EXPECTED_VERSION" "$PRIVATE_ROOT/serve-smoke.json"
~~~

This exercises the actual frontend client against the API, records generated
outputs, failures, round-trip latency and server resident memory before and
after each request. It does not measure GPU memory or verify browser rendering.
Receipts contain outputs and must remain private. A synthetic test is not a
trained-model inference receipt.
