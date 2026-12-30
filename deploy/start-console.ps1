param(
    [Parameter(Mandatory=$true)][string]$Studio,
    [string]$Python = 'python',
    [string]$Config = "$env:LOCALAPPDATA\CsangoLLM\private-data\console-config.json",
    [int]$Port = 18770,
    [switch]$Rebuild
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$site = Join-Path $env:LOCALAPPDATA 'CsangoLLM\console-site'
$log = Join-Path $env:LOCALAPPDATA 'CsangoLLM\console.log'
Start-Transcript -Path $log -Append | Out-Null
try {
    $projectHead = & git -C $project rev-parse HEAD
    if ($LASTEXITCODE) { throw 'Project revision unavailable' }
    $studioHead = & git -C $Studio rev-parse HEAD
    if ($LASTEXITCODE) { throw 'Studio revision unavailable' }
    $revision = "$projectHead $studioHead"
    $marker = Join-Path $site '.source-revisions'
    $previous = if (Test-Path -LiteralPath $marker) { Get-Content -LiteralPath $marker -Raw } else { '' }
    if ($Rebuild -or $previous.Trim() -ne $revision -or !(Test-Path (Join-Path $site 'index.html'))) {
        & $Python (Join-Path $PSScriptRoot 'build-console.py') --studio $Studio --output $site
        if ($LASTEXITCODE) { throw 'Console build failed' }
        Set-Content -LiteralPath $marker -Value $revision -Encoding ASCII
    }
    $env:PYTHONPATH = Join-Path $project 'src'
    & $Python (Join-Path $PSScriptRoot 'console.py') --site $site --config $Config --port $Port
    if ($LASTEXITCODE) { throw 'Console exited with an error' }
} finally {
    Stop-Transcript | Out-Null
}
