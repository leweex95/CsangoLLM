# TextGenHub connectivity

The E04 probe checks an existing local ChatGPT session with a fixed synthetic
prompt. It never accepts a dataset or prints provider logs. It measures elapsed
time and verifies the installed package version. It does not establish a model
identity or a scored translation baseline.

On Windows, install the public release into a separate Python 3.13 environment.
Run the following from the repository root in PowerShell.

```powershell
py -3.13 -m venv .\artifacts\textgenhub-351
& .\artifacts\textgenhub-351\Scripts\python.exe -m pip install 'https://github.com/leweex95/textgenhub/archive/refs/tags/v3.5.1.zip'
& .\artifacts\textgenhub-351\Scripts\textgenhub.exe sessions list
$env:PYTHONPATH = (Resolve-Path .\src).Path
& .\.venv\Scripts\python.exe -m csango_llm.evaluation.providers.textgenhub_probe --executable (Resolve-Path .\artifacts\textgenhub-351\Scripts\textgenhub.exe).Path --session 6
```

Use the index of an existing authorized session from the list. An optional
`--model` requests the exact picker label and stops on selection failure. The
probe still reports model identity as unverified. It uses one request and no
automatic rate-limit retries. TextGenHub owns browser cleanup and lock recovery.

The real E04 benchmark remains conditional on approval to send the particular
validation inputs to the provider, verifiable model identity, and a bounded
evaluation protocol. Keep private prompts and responses out of Git and logs.
