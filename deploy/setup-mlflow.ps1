param([string]$Storage = "$env:LOCALAPPDATA\CsangoLLM\mlflow", [int]$Port = 5000)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $Storage | Out-Null
$venv = Join-Path $Storage 'venv'
if (!(Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
    python -m venv $venv
    if ($LASTEXITCODE) { throw 'Virtual environment creation failed' }
}
if (!(Test-Path (Join-Path $venv 'Scripts\mlflow.exe'))) {
    & (Join-Path $venv 'Scripts\python.exe') -m pip install 'mlflow==3.19.0'
    if ($LASTEXITCODE) { throw 'MLflow installation failed' }
}
$launcher = Join-Path $Storage 'start-mlflow.ps1'
@'
param([string]$Storage, [int]$Port)
$ErrorActionPreference = 'Stop'
$db = (Join-Path $Storage 'tracking.db').Replace('\','/')
$artifacts = Join-Path $Storage 'artifacts'
New-Item -ItemType Directory -Force -Path $artifacts | Out-Null
$log = Join-Path $Storage 'server.log'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'
# Windows PowerShell treats native stderr as an error under Stop.
$ErrorActionPreference = 'Stop'
$executable = Join-Path $Storage 'venv\Scripts\mlflow.exe'
$arguments = "server --host 127.0.0.1 --port $Port --waitress-opts=--threads=4 --backend-store-uri `"sqlite:///$db`" --registry-store-uri `"sqlite:///$db`" --artifacts-destination `"$artifacts`""
$process = Start-Process -FilePath $executable -ArgumentList $arguments -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError (Join-Path $Storage 'server-error.log') -Wait -PassThru
exit $process.ExitCode
'@ | Set-Content -LiteralPath $launcher -Encoding UTF8
$arguments = "-NoProfile -WindowStyle Hidden -File `"$launcher`" -Storage `"$Storage`" -Port $Port"
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments
$trigger = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName 'CsangoLLM MLflow' -Action $action -Trigger $trigger -Settings $settings -Description 'Loopback CsangoLLM MLflow tracking and registry' -Force | Out-Null
Start-ScheduledTask -TaskName 'CsangoLLM MLflow'
