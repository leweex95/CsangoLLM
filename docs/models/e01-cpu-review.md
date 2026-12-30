# E01 CPU comparison and review

This development-only comparison uses the 30 self-authored Hungarian prompts in
[hu_eval.py](hu_eval.py). It does not evaluate Northern Csángó fidelity. The
historical Qwen GPU review is separate evidence. Review the two new CPU runs
against each other with the same rubric.

The Mistral GGUF is the Apache-2.0
[bartowski quantization](https://huggingface.co/bartowski/Mistral-7B-Instruct-v0.3-GGUF/blob/61fd4167fff3ab01ee1cfe0da183fa27a944db48/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf)
at revision `61fd4167fff3ab01ee1cfe0da183fa27a944db48`. Its file SHA256 is
`1270d22c0fbb3d092fb725d4d96c457b7b687a5f5a715abe1e818da303e562b6`.

The runner requires the pinned Qwen and Mistral GGUF hashes and the Windows
llama.cpp b13638 runtime recorded in [the manifest](e01_runtime_win64.json).
It checks the executable and DLL hashes before running. Models are loaded one
at a time on CPU, with six threads and an offline loopback server. A new output
directory under ignored `artifacts/` is required. No model is downloaded.

```powershell
python docs/models/compare_cpu.py --run `
  --model qwen `
  --server artifacts/f05-runtime/llama-b13638/llama-server.exe `
  --qwen artifacts/f05-runtime/Qwen3-4B-Instruct-2507-Q4_K_M.gguf `
  --output artifacts/e01-cpu-comparison `
  --model-timeout 1800

python docs/models/compare_cpu.py --run --resume --model mistral `
  --server artifacts/f05-runtime/llama-b13638/llama-server.exe `
  --mistral <local-mistral-gguf-path> --output artifacts/e01-cpu-comparison `
  --model-timeout 1800
```

The timeout is per model, in seconds, and includes startup. Resume checks the
run configuration, case alignment and completed checkpoint hashes. A malformed
partial checkpoint is rejected for manual inspection. The run uses one
warm-up, seed 42 plus the case index, temperature 0.7, top-p 0.8, top-k 20,
and a 128-token cap. Automatic regex scores are diagnostic only. Keep raw
outputs local and uncommitted. A failed run can leave partial files for diagnosis.

Prepare the review only after both runs complete.

```powershell
python docs/models/review_cpu.py --prepare --run artifacts/e01-cpu-comparison --review artifacts/e01-cpu-review
```

Give the reviewer only `worksheet.json`. Keep `key.json` and raw output from
the reviewer. Labels A and B are randomized per case with seed 42. For each
slot, replace the null decision and reason. Use `pass` with `correct`,
`uncertain` with `uncertain`, or `fail` with `grammar`, `meaning`, `omission`,
`addition`, `instruction` or `truncated`. Review grammar, meaning and factual
preservation, negation, genuine paraphrase when requested, and explicit output
restrictions. Extra explanations, contradictions and truncated answers fail.
Accept valid alternatives even when the automatic regex rejects them.
Uncertainty does not pass. Record reviewer identity and date in the local handoff.

```powershell
python docs/models/review_cpu.py --score --run artifacts/e01-cpu-comparison --review artifacts/e01-cpu-review
```

Scoring verifies the original output hashes, case alignment, masked mapping and
unchanged worksheet content. It requires all 60 decisions and reports paired
and per-category counts. The tool does not establish reviewer independence or
automatically select a model. The existing E01 gate remains unchanged.
