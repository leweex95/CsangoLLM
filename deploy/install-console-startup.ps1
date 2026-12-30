param(
    [Parameter(Mandatory=$true)][string]$Studio,
    [Parameter(Mandatory=$true)][string]$Config,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$studioPath = (Resolve-Path -LiteralPath $Studio).Path
$configPath = (Resolve-Path -LiteralPath $Config).Path
$pythonPath = (Get-Command $Python).Source
$helper = Join-Path $PSScriptRoot 'start-console-hidden.ps1'
$startup = [Environment]::GetFolderPath('Startup')
$link = Join-Path $startup 'CsangoLLM Console.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$shortcut.Arguments = "-NoProfile -WindowStyle Hidden -File `"$helper`" -Project `"$project`" -Studio `"$studioPath`" -Python `"$pythonPath`" -Config `"$configPath`""
$shortcut.WindowStyle = 7
$shortcut.Save()
& $helper -Project $project -Studio $studioPath -Python $pythonPath -Config $configPath
