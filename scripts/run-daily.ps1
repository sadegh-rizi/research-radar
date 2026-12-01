# Runs the daily radar: promote ticked items, fetch, write today's digest.
# Called by the Windows scheduled task (see install-task.ps1).
$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
New-Item -ItemType Directory -Force -Path "$repo\logs" | Out-Null
$log = "$repo\logs\radar-$(Get-Date -Format yyyy-MM-dd).log"
& "$repo\.venv\Scripts\python.exe" -m radar daily *>> $log
exit $LASTEXITCODE
