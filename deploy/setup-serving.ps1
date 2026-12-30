param(
    [string]$Python = 'python',
    [string]$Config = "$env:LOCALAPPDATA\CsangoLLM\private-data\console-config.json"
)
$ErrorActionPreference = 'Stop'
if (!(Test-Path -LiteralPath $Config)) { throw 'Create the private console configuration first' }
$pythonPath = (Get-Command $Python).Source
$launcher = Join-Path $PSScriptRoot 'start-serving.ps1'
$arguments = "-NoProfile -WindowStyle Hidden -File `"$launcher`" -Python `"$pythonPath`" -Config `"$Config`""
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments
$trigger = New-ScheduledTaskTrigger -AtLogOn -User ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName 'CsangoLLM Serving' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName 'CsangoLLM Serving'
