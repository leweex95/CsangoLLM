# Real inference adapter

The adapter loads a local, verified Qwen checkpoint using Transformers and
bitsandbytes NF4 on CUDA. It can attach a verified local PEFT adapter. The
F05 llama.cpp CPU route remains available separately under `deploy/`.
No model files are bundled. The selected E01 checkpoint is provisional.

Create a private runtime manifest next to the model directories. Supply the
complete file inventory and SHA-256 for each directory. The fields below
illustrate the format. Replace the placeholders with verified values.

    {
      "model_id": "Qwen/Qwen3-4B-Instruct-2507",
      "revision": "cdbee75f17c01a7cc42f958dc650907174af0554",
      "runtime": "nf4",
      "base_dir": "base",
      "base_files": {"config.json": "<sha256>", "tokenizer_config.json": "<sha256>",
                     "model.safetensors": "<sha256>"},
      "max_input_tokens": 1024,
      "max_new_tokens": 256
    }

Include every actual file, including tokenizer files and all weight shards.
For an adapter, add `adapter_dir` and `adapter_files` with its complete
inventory. Keep the manifest and files in trusted private storage. The
manifest binds local bytes to the declared E01 revision. Verify their origin
when preparing the inventory. No downloads occur during loading.

Create a `RuntimeConfig` with `from_manifest(runtime_path, selection_path)`,
where the selection path points to `docs/models/base_model_manifest.json`.
Construct `RealProvider(config)` and call `warmup()` before attaching it to
the F02 `Service`. `available()` becomes true after loading. The provider
serializes access to its model and rejects input beyond the token budget.
The F02 API supplies request timeouts and concurrency limits.

## Serve a trained LoRA locally

After a real QLoRA run, place the base model and the exported `adapter`
directory beside a private runtime manifest as described above. Include every
file in the inventory, including tokenizer files. Use the actual E01 model
revision and verify the export against the training report. The adapter config
must identify the same base model. Keep model weights and manifests outside
the public repository.

From the repository root, with the CUDA inference dependencies installed:

    python -m csango_llm.inference.serve_adapter --manifest $runtimeManifest --port 8000 --origin http://localhost:3000
    curl.exe http://127.0.0.1:8000/health

The command verifies local files and warms up the adapter before listening.
It binds to loopback and uses the existing JSON translation API. The web client
can point at `http://127.0.0.1:8000`. Use the actual web origin in `--origin`.
Requests are serialized and timeouts default to 120 seconds. Model and request
text are not logged by the HTTP transport. The server requires CUDA and a
locally trained PEFT adapter. It does not download weights or expose a public
endpoint. Use a separate authenticated deployment if public hosting is ever
authorized.

Startup and HTTP integration are covered with synthetic fixtures in CI. A real
adapter must still be loaded and evaluated on the target GPU before claiming
deployment success. Use validation data for iteration and keep the final test
sealed.
