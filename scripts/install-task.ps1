# Registers a Windows scheduled task that runs the radar every morning.
# Run once in PowerShell:  .\scripts\install-task.ps1   (optionally -At "06:45")
param([string]$At = "06:30")
$repo = Split-Path -Parent $PSScriptRoot
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$repo\scripts\run-daily.ps1`""
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# StartWhenAvailable: if the PC was off or asleep at that time, run as soon as it is on.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
  -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "research-radar daily" -Action $action -Trigger $trigger `
  -Settings $settings -Description "Fetch papers, calls and positions; write the daily digest into the vault." -Force
Write-Host "Registered 'research-radar daily' at $At. Logs: $repo\logs"
