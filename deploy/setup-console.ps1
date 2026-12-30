param(
    [Parameter(Mandatory=$true)][string]$Snapshot,
    [Parameter(Mandatory=$true)][string]$Assignments,
    [Parameter(Mandatory=$true)][string]$Quarantine,
    [Parameter(Mandatory=$true)][string]$Studio,
    [string]$Python = 'python',
    [string]$GitHubActor = '',
    [switch]$AtLogon
)
$ErrorActionPreference = 'Stop'
$private = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'CsangoLLM\private-data'))
foreach ($path in @($Snapshot, $Assignments, $Quarantine)) {
    $resolved = (Resolve-Path -LiteralPath $path).Path
    if (!$resolved.StartsWith($private + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Dataset paths must remain in private research storage'
    }
}
$protocol = Join-Path $private 'console-protocol.json'
$policy = Join-Path $private 'console-policy.json'
$config = Join-Path $private 'console-config.json'
if (Test-Path -LiteralPath $config) { throw 'Console configuration already exists' }
if (!(Test-Path -LiteralPath $protocol)) {
    '{"prompt":"{source}","decoding":{"max_new_tokens":64,"do_sample":false}}' | Set-Content -LiteralPath $protocol -Encoding UTF8
}
if (!(Test-Path -LiteralPath $policy)) {
    '{"minimum_gain":1.0,"bootstrap":1000,"seed":42}' | Set-Content -LiteralPath $policy -Encoding UTF8
}
@{
    snapshot = (Resolve-Path -LiteralPath $Snapshot).Path
    assignments = (Resolve-Path -LiteralPath $Assignments).Path
    quarantine = (Resolve-Path -LiteralPath $Quarantine).Path
    root = (Join-Path $private 'operations')
    releases = (Join-Path $private 'official-releases')
    protocol = $protocol
    policy = $policy
    models = 'qwen17,qwen4'
    devices = '0'
    github_actor = $GitHubActor
} | ConvertTo-Json | Set-Content -LiteralPath $config -Encoding UTF8
if ($AtLogon) {
    $launcher = Join-Path $PSScriptRoot 'launch_console.py'
    $pythonPath = (Get-Command $Python).Source
    $windowless = Join-Path (Split-Path $pythonPath) 'pythonw.exe'
    $taskPython = if (Test-Path -LiteralPath $windowless) { $windowless } else { $pythonPath }
    $studioPath = (Resolve-Path -LiteralPath $Studio).Path
    $arguments = "-I -S `"$launcher`" --studio `"$studioPath`" --config `"$config`""
    $action = New-ScheduledTaskAction -Execute $taskPython -Argument $arguments
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName 'CsangoLLM Console' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName 'CsangoLLM Console'
    & (Join-Path $PSScriptRoot 'setup-serving.ps1') -Python $pythonPath -Config $config
}
