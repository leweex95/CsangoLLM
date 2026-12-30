param(
    [Parameter(Mandatory=$true)][string]$Project,
    [Parameter(Mandatory=$true)][string]$Studio,
    [Parameter(Mandatory=$true)][string]$Python,
    [Parameter(Mandatory=$true)][string]$Config
)
$ErrorActionPreference = 'Stop'
try {
    try {
        Invoke-RestMethod 'http://127.0.0.1:18770/api/status' -TimeoutSec 3 | Out-Null
        exit 0
    } catch {}
    $launcher = Join-Path $Project 'deploy/launch_console.py'
    $arguments = "-I -S `"$launcher`" --studio `"$Studio`" --config `"$Config`""
    Start-Process -FilePath $Python -ArgumentList $arguments -WorkingDirectory $Project -WindowStyle Hidden
} catch {
    $log = Join-Path $env:LOCALAPPDATA 'CsangoLLM/console-startup.log'
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format o) $($_.Exception.Message)"
    throw
}
