# Resume a private B08 source review

Generate a new offline review page from the same pair batch and the exported
review JSON. Supply the original batch checksum and paths under
`LOCALAPPDATA/CsangoLLM/private-data`.

```powershell
python -m csango_llm.data.release.source_review page --pairs $pairs --pairs-sha256 $hash --review $savedReview --output $newPage
```

Open the new page locally. Existing decisions and checks are restored after
batch and decision validation. Editing a check resets that entry to unreviewed.
Export the updated review before closing. Use a new output path on each run.
The review remains owner local and requires independent verification where
specified by the release criteria.
