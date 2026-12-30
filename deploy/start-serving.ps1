param(
    [string]$Python = 'python',
    [string]$Config = "$env:LOCALAPPDATA\CsangoLLM\private-data\console-config.json"
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$settings = Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
$port = if ($settings.inference_port) { [int]$settings.inference_port } else { 18001 }
if ($port -notin @(18000, 18001)) { throw 'Unsupported local inference port' }
$env:PYTHONPATH = Join-Path $project 'src'
$log = Join-Path $env:LOCALAPPDATA 'CsangoLLM\serving.log'
Start-Transcript -Path $log -Append | Out-Null
try {
    & $Python -m csango_llm.deployment.serve --root $settings.root serve --port $port
    if ($LASTEXITCODE) { throw 'Serving process exited with an error' }
} finally {
    Stop-Transcript | Out-Null
}
