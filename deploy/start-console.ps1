param(
    [Parameter(Mandatory=$true)][string]$Studio,
    [string]$Python = 'python',
    [string]$Config = "$env:LOCALAPPDATA\CsangoLLM\private-data\console-config.json",
    [int]$Port = 18770
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$site = Join-Path $env:LOCALAPPDATA 'CsangoLLM\console-site'
& $Python (Join-Path $PSScriptRoot 'build-console.py') --studio $Studio --output $site
if ($LASTEXITCODE) { throw 'Console build failed' }
$env:PYTHONPATH = Join-Path $project 'src'
& $Python (Join-Path $PSScriptRoot 'console.py') --site $site --config $Config --port $Port
exit $LASTEXITCODE
