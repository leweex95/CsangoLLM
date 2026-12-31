# Run from a reviewed, commit-pinned copy of this script.
# Installs per-user components and opens the same dashboard on loopback.
$ErrorActionPreference = 'Stop'
$projectCommit = 'f981fe2e9a44e8c54a48fe047942a6fede186e5a'
$studioCommit = 'ea88161c1a22a657da89e01c707524a7c519a0a5'
$root = Join-Path $env:LOCALAPPDATA 'CsangoLLM/bootstrap'
$private = Join-Path $env:LOCALAPPDATA 'CsangoLLM/private-data'
$project = Join-Path $root 'project'
$studio = Join-Path $root 'studio'
$config = Join-Path $private 'console-config.json'
$dashboard = 'http://127.0.0.1:18770/'

function Test-Console {
    try { return (Invoke-RestMethod ($dashboard + 'api/health') -TimeoutSec 3).console -eq $true }
    catch { return $false }
}
function Test-MLflow {
    try { return (Invoke-WebRequest 'http://127.0.0.1:5000/health' -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 }
    catch { return $false }
}
function Install-Prerequisite([string]$Id) {
    if (!(Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "Install $Id from its official publisher, then rerun this script. Windows Package Manager is unavailable."
    }
    & winget install --id $Id --exact --source winget --scope user --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Installation failed for $Id." }
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' +
        [Environment]::GetEnvironmentVariable('Path','User')
}
function Find-Python {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        $result = & $launcher.Source -3.11 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $result -and (Test-Path -LiteralPath $result)) { return $result.Trim() }
    }
    $candidate = Join-Path $env:LOCALAPPDATA 'Programs/Python/Python311/python.exe'
    if (Test-Path -LiteralPath $candidate) { return $candidate }
    return $null
}
function Get-PinnedRepository([string]$Url, [string]$Target, [string]$Commit) {
    if (!(Test-Path -LiteralPath $Target)) {
        & git clone --no-checkout $Url $Target
        if ($LASTEXITCODE -ne 0) { throw 'Repository download failed.' }
        & git -C $Target fetch origin $Commit
        if ($LASTEXITCODE -ne 0) { throw 'Pinned revision unavailable.' }
        & git -C $Target checkout -B master $Commit
        if ($LASTEXITCODE -ne 0) { throw 'Pinned checkout failed.' }
    }
    $head = & git -C $Target rev-parse HEAD
    $changes = & git -C $Target status --porcelain --untracked-files=all
    $origin = & git -C $Target remote get-url origin
    if ($LASTEXITCODE -ne 0 -or $head -ne $Commit -or $changes -or $origin -ne $Url) {
        throw 'Existing bootstrap checkout differs from the pinned source. It was left untouched.'
    }
}

if (!(Test-Path variable:IsWindows) -and $env:OS -ne 'Windows_NT') { throw 'Windows is required.' }
if (Test-Console) {
    if (!(Test-MLflow)) {
        $existingTask = Get-ScheduledTask -TaskName 'CsangoLLM MLflow' -ErrorAction SilentlyContinue
        if ($existingTask) { Start-ScheduledTask -TaskName 'CsangoLLM MLflow' }
        else { Write-Warning 'The console is running but no existing MLflow task was found.' }
    }
    Write-Host 'The existing CsangoLLM workspace is running.'
    Start-Process $dashboard
    exit 0
}
$shortcut = Join-Path ([Environment]::GetFolderPath('Startup')) 'CsangoLLM Console.lnk'
if (Test-Path -LiteralPath $shortcut) {
    throw 'An existing CsangoLLM startup shortcut was preserved. Review it before replacing it.'
}
Write-Host 'This installs per-user Python/Git if needed, MLflow, and a startup shortcut.'
Write-Host 'It downloads pinned public source and Python packages. Existing private data is preserved.'
$answer = Read-Host 'Continue? [Y/N]'
if ($answer -notmatch '^(y|yes)$') { exit 0 }
if (!(Get-Command git -ErrorAction SilentlyContinue)) { Install-Prerequisite 'Git.Git' }
if (!(Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git is unavailable. Restart PowerShell and rerun.' }
$python = Find-Python
if (!$python) { Install-Prerequisite 'Python.Python.3.11'; $python = Find-Python }
if (!$python) { throw 'Python 3.11 is unavailable. Restart PowerShell and rerun.' }
$env:Path = (Split-Path -Parent $python) + ';' + $env:Path
New-Item -ItemType Directory -Force -Path $root,$private | Out-Null
Get-PinnedRepository 'https://github.com/leweex95/CsangoLLM.git' $project $projectCommit
Get-PinnedRepository 'https://github.com/leweex95/CsangoLLM-pages.git' $studio $studioCommit
if (!(Test-Path -LiteralPath $config)) {
    [IO.File]::WriteAllText($config, '{}', (New-Object Text.UTF8Encoding($false)))
    Write-Host 'No private dataset configured. The dashboard will start with public aggregate views.'
}
if (!(Test-MLflow)) {
    $task = Get-ScheduledTask -TaskName 'CsangoLLM MLflow' -ErrorAction SilentlyContinue
    if ($task) { Start-ScheduledTask -TaskName 'CsangoLLM MLflow' }
    else { & (Join-Path $project 'deploy/setup-mlflow.ps1') }
}
& (Join-Path $project 'deploy/install-console-startup.ps1') -Python $python -Studio $studio -Config $config
for ($i=0; $i -lt 60; $i++) {
    if ((Test-Console) -and (Test-MLflow)) {
        $desktopLink = Join-Path ([Environment]::GetFolderPath('Desktop')) 'CsangoLLM.url'
        if (!(Test-Path -LiteralPath $desktopLink)) {
            [IO.File]::WriteAllText($desktopLink, "[InternetShortcut]`r`nURL=$dashboard`r`n")
        }
        Start-Process $dashboard
        exit 0
    }
    Start-Sleep -Seconds 2
}
throw 'Console did not start. Inspect the CsangoLLM console logs in LocalAppData.'
