# Private CPU LoRA research

The V1 adapter prepares weakly supervised training pairs from the local studio
export and frozen B04/B07 metadata. It checks source anchors, rights, group
isolation and quarantine. It removes standalone editorial brackets, pipe
markers and isolated schwa tokens from model-facing text. Original evidence
remains unchanged. Bulk review is recorded as weak supervision.

The CPU runner loads a local Hugging Face causal model and trains a PEFT LoRA
adapter offline. It is a small exploratory LoRA run, without quantization.
Use the existing QLoRA runner for a GPU-backed quantized experiment. Model
weights, datasets, reports and adapter files must stay in approved private
storage. The commands below use variables for local paths.

```powershell
python -m csango_llm.data.processing.v1_research --studio $studio --candidates $trainCandidates --manifest $b04Manifest --assignments $assignments --quarantine $quarantine --registry $registry --output $newSnapshot
python -m csango_llm.training.cpu_research --dataset "$newSnapshot/train.jsonl" --model $localModel --output $newRun --steps 24 --threads 4
python -m csango_llm.evaluation.cpu_proxy --base $localModel --run $newRun --frozen $b04Directory --registry $registry --output $newProxyReport --count 8
python -m csango_llm.inference.cpu_adapter --base $localModel --run $newRun --port 8000 --origin http://localhost:3000
```

The proxy generates Hungarian inputs locally from validation targets using the
base model, then compares base and adapter on the same inputs. Its aggregate
metrics describe a round-trip proxy and cannot establish translation quality
on independently written Hungarian. The test payload is never opened. Use
human-paired validation when available and reserve the frozen test for a final
evaluation. The server binds to loopback and uses the existing translation API.
Keep monitoring receipts local and label proxy runs clearly.
