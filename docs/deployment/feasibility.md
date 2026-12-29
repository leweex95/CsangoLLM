# F05 — PASS

Hosting decision and local infrastructure checks are complete. Runtime
measurements and remaining model-quality gates are recorded below.

## Decision

Use the local static translator and a loopback llama.cpp inference server for
the live PoC. This route has no hosting fee and keeps prompts on the machine.
It requires local GGUF weights and a compatible runtime. The deployment adapter is a
temporary integration path for F07 to review against its inference service.

GitHub Pages is the optional public portfolio route for this public repository.
Publish only approved static material and actual aggregate results after owner
authorization. Mark it non-live unless a separately approved HTTPS inference
endpoint exists. Pages serves HTML, CSS and JavaScript and cannot run inference.
No site was published.

Hugging Face CPU Basic is a conditional hosted alternative. Its hourly compute
price is zero, but current documentation requires a paid account plan to create
a Gradio or Docker compute Space. Static Spaces are free and cannot run the
model. Do not assume an eligible account or start a subscription. If the owner
already has eligibility and approves hosting and data transfer, evaluate a
single CPU Space first. Hosted runtime configuration, authentication and abuse
controls require review before exposing inference. GPU upgrades incur charges
and require separate approval.

## Verified provider limits

| Route | Limits and requirements |
| --- | --- |
| [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) | Public repositories on Free; published site ≤1 GB, 100 GB/month soft bandwidth, 10-minute deployment timeout, 10 builds/hour soft limit with custom Actions workflows exempt. No server runtime. Pages is unsuitable for sensitive transactions. [Publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) requires repository settings and authorized deployment. |
| [HF Spaces](https://huggingface.co/docs/hub/spaces-overview) | CPU Basic 2 vCPU, 16 GB RAM, 50 GB ephemeral runtime disk, free hourly rate subject to [plan eligibility](https://huggingface.co/docs/huggingface_hub/guides/manage-spaces). Outbound ports 80, 443 and 8080. Free hardware sleeps when idle; [GPU/CPU lifecycle docs](https://huggingface.co/docs/hub/spaces-gpus) state 48 hours for CPU Basic. Restart can require loading weights again. No guaranteed cold-start latency or always-on availability. [Storage](https://huggingface.co/docs/hub/spaces-storage) describes ephemeral disks and read-only model mounts. |
| [Kaggle notebooks](https://www.kaggle.com/docs/notebooks) | Documented CPU/GPU editing sessions up to 12 hours and 20 GB auto-saved working space. [GPU usage](https://www.kaggle.com/docs/efficient-gpu-usage) is quota-limited. Account, quota and internet permissions are unverified. Session-bound notebooks are suitable for approved training experiments, not persistent public serving. |
| Local | No provider quota or hosting charge. Availability depends on the laptop, process and network. Keep both services bound to loopback. |

These are documented limits, not measurements of deployed services. No hosted
request latency or cold-start time was measured. Recheck account terms and
quotas before deployment. Public access to a model does not grant rights to
upload training data or adapters.

## Memory and disk

E01 provisionally selects `Qwen/Qwen3-4B-Instruct-2507` at
`cdbee75f17c01a7cc42f958dc650907174af0554`. The [model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)
and [license](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/LICENSE)
identify Apache-2.0. Preserve license and applicable notices and identify
modifications if redistributing. Check adapter and data rights independently.

E01 reports about 8.05 GB of BF16 weights. A 4-bit payload has a theoretical
floor of about 2 GB for 4 billion parameters. Budget approximately 2.5–3.2 GB
for a mixed-precision Q4_K_M GGUF including quantization overhead. Conversion
also needs space for the original weights and intermediate files. These are
planning estimates, not measured file sizes. The [pinned config](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/config.json)
has 36 layers, 8 KV heads and head dimension 128. At 2,048 tokens, one slot
with 16-bit K and V needs roughly 288 MiB for KV alone. Runtime buffers,
mapping and OS overhead add to this. Start with one slot and budget 4–6 GB
for the process, then measure actual resident memory and latency.

The local Windows environment reported 31.78 GiB physical RAM and 8.50 GiB
available at inspection. Available RAM fluctuates. This suggests quantized CPU
inference is plausible on this EliteBook, subject to runtime and quality tests.
The 16 GB hosted CPU tier also appears to fit the estimate, with only two vCPUs
and uncertain throughput. GPU serving is unnecessary for initial validation.

## Pinned Windows CPU installation

Run `powershell -NoProfile -ExecutionPolicy Bypass -File deploy/setup-windows.ps1`
from the repository root. Add `-DownloadFallback` only if the primary is
impractical. The script downloads public files into ignored `artifacts/f05-runtime`,
checks SHA-256, and extracts the official [llama.cpp b13638 Windows CPU release](https://github.com/ggml-org/llama.cpp/releases/tag/b13638).
It prints the path to `llama-server.exe`. The pinned ZIP is 27,764,963 bytes.
The execution-policy option applies to this PowerShell process only.

The primary [Unsloth GGUF card](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9)
declares Apache-2.0 and identifies Qwen3-4B-Instruct-2507 as the base.
The Q4_K_M file is 2,497,281,120 bytes, SHA-256
`3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`.
The publisher does not establish an independently verified conversion from
E01's exact base revision. Treat it as a runtime proxy until that lineage is
verified. For a strict comparison, convert the pinned E01 weights locally.
The [ggml-org fallback](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/tree/daeb8e2d528a760970442092f6bf1e55c3b659eb)
declares Apache-2.0 and identifies Qwen3-1.7B as the base. Its Q4_K_M file is
1,282,439,264 bytes, SHA-256
`d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5`.
The script pins both repository revisions and checks these hashes.

E01's [Hungarian benchmark](../models/hu-benchmark-results.md) scored 4B
2/4 and 1.7B 1/4 on the full gate. Neither passed. Keep 4B provisional
for runtime work and review the failed development cases before final baselines
or training. No Csángó quality is established by this benchmark.

## Local startup

Prerequisites are Node 22+, Python 3.11 and a compatible `llama-server` build
from [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).
Obtain or convert the pinned weights to GGUF only after owner approval for the
download. Record the runtime version, source revision, GGUF SHA-256 and license
in approved storage. Keep weights outside Git. A trained adapter requires its
own compatible conversion and F07 validation before use.

From the repository root, run these in separate terminals. Replace the model
path and checksum with actual local values.

```powershell
llama-server -m C:\models\qwen3-4b-q4_k_m.gguf --host 127.0.0.1 --port 8081 -c 2048 -np 1 -ngl 0
```

```powershell
python deploy/serve.py --model-id Qwen/Qwen3-4B-Instruct-2507 --version '<actual-sha256>' --origin http://localhost:8080
```

```powershell
node deploy/build-static.mjs artifacts/f05-static http://localhost:8000
python -m http.server 8080 --bind 127.0.0.1 --directory artifacts/f05-static
```

Open `http://localhost:8080`. Check `Invoke-RestMethod http://localhost:8000/health`
and submit a short self-authored Hungarian sentence. The adapter exposes
`POST /translate` and `GET /health`, sends a chat completion to llama.cpp,
and returns the A02 response shape. It accepts one inference at a time.
The deployment build sets a 180-second browser timeout. The backend waits up
to 120 seconds for its upstream. Long inputs can exceed the 2,048-token context;
reduce input or deliberately increase context after measuring memory. Output
is capped at 256 tokens and may be truncated. Review translation quality with
F07 and E01 before calling the service ready.

The API URL can be set at build time or via the existing `?api=` query option.
For a different frontend origin, pass its exact scheme, host and port to
`--origin`. Browser access to a local API from a public HTTPS page can be
blocked by browser private-network rules. Prefer the local frontend for local
inference. CORS is not authentication. This adapter binds to loopback and is
not a production public server. Do not expose it directly to the internet.

## Public deployment and secrets

For a static-only portfolio, build the existing frontend with
`node web/translator/build.mjs artifacts/portfolio` and include approved
aggregate results when available. Clearly label any mock as illustrative.
The owner may configure Pages to publish the reviewed static artifact using a
custom Actions workflow. Coordinate CI changes with A01. Do not publish the
repository root or model files. No workflow or repository settings changed.

For a later approved hosted service, terminate TLS at the host, restrict CORS
to the Pages origin, enforce authentication, rate and request limits, and check
health and cold-start behavior. Store any host credentials in the host's
secret store, never in the frontend or URL. Use private approved model storage
for adapters and restrict access to authorized operators. Do not log prompts or
responses. Review training, derivative distribution and user-input processing
rights before any transfer. The local adapter intentionally does not implement
public authentication or a hosted deployment.

## CPU benchmark

Run the following after setup. The benchmark checks the model hash, starts the
server with CPU-only layers, a 2,048-token context and one slot, measures three
self-authored prompts, and calls the real HTTP adapter. It stops both processes
afterward. The log and JSON stay under ignored `artifacts/`.

```powershell
$server = (Get-ChildItem artifacts/f05-runtime/llama-b13638 -Recurse -Filter llama-server.exe | Select-Object -First 1).FullName
python deploy/benchmark_cpu.py --server $server --model artifacts/f05-runtime/Qwen3-4B-Instruct-2507-Q4_K_M.gguf --model-id Qwen/Qwen3-4B-Instruct-2507 --sha256 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597 --output artifacts/f05-runtime/bench-4b.json
```

For 4B, the measured startup was 7.6262 s and Windows peak working set was
4,684,132,352 bytes (4.36 GiB). First content arrived after 4.2955, 2.1070 and
2.3623 s. Server generation rates were 1.58, 2.93 and 3.29 tokens/s for 14,
18 and 23 tokens respectively. The first request had no prompt cache; later
requests reused 22 tokens. The real adapter returned healthy and translated a
self-authored input in 3,657 ms with a warm prefix. Startup excludes hashing
and download. Peak working set covers the server process, excluding the OS and
adapter. Streaming TTFT includes HTTP and first-content delivery. These are
single-run observations, not a latency guarantee.

At roughly 3 tokens/s after warm-up, 4B is slow for interactive requests and
can exceed the original frontend's 15-second timeout. The deployment build
uses 180 seconds. To compare the smaller model, run setup with
`-DownloadFallback`, then run the same benchmark with the following arguments.

```powershell
python deploy/benchmark_cpu.py --server $server --model artifacts/f05-runtime/Qwen3-1.7B-Q4_K_M.gguf --model-id Qwen/Qwen3-1.7B --sha256 d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5 --output artifacts/f05-runtime/bench-1.7b.json
```

The 1.7B run started in 3.8196 s and peaked at 2,130,538,496 bytes
(1.98 GiB). TTFT was 2.3820, 1.1808 and 1.5137 s. Generation rates were
3.20, 3.95 and 6.93 tokens/s for 12, 15 and 21 tokens. The last rate varied
substantially across this small sample. The real adapter passed health and
translation with 1,172 ms warm latency. Both models used the same runtime,
context, CPU settings and prompts. Fallback chat disables thinking.

Use 4B provisionally for F07 quality comparisons because of E01's stronger
translation result. The 1.7B option is faster and uses less RAM for interactive
demonstrations. Neither passed E01's full Hungarian gate. GGUF conversion
lineage and final model quality remain open, and no trained adapter was tested.
F07 is ready for local runtime integration and repeatable smoke checks. Final
model acceptance requires the E01 quality gate and the approved trained model.

## Evidence and handoff

`python -m unittest discover -s deploy -p 'test_*.py' -v` exercises real
loopback HTTP health, translation routing, validation and CORS with a synthetic
upstream. `node deploy/build-static.mjs artifacts/f05-static http://localhost:8000`
and `node --check artifacts/f05-static/app.js` verify the static build.
The synthetic checks verify infrastructure only. The CPU benchmark separately
exercised real local inference and the adapter. No GPU, paid API, external
corpus transfer or public deployment was used. F07 can integrate the local
runtime and repeat the real adapter smoke. F06 can use the static build and
deployment decision for the portfolio handoff.

The local checks passed five tests, Ruff, Python compilation, static build and
JavaScript syntax validation. Paid API and GPU use were zero, with zero incurred
hosting or compute cost. Git integration was recovered in a separate clone.
The CI workflow runs Ruff, Pyright and pytest on PRs and pushes to master. The
deploy unittest command above remains a separate targeted check. The supplied
F05 assignment and E01 manifest provided the prerequisite evidence.
