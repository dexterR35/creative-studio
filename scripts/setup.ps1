param([switch]$Model)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw 'Setup command failed. See output above.' } }
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) { py -3.12 -m venv .venv; Check-Exit }
& '.\.venv\Scripts\python.exe' -m pip install -r backend/requirements.txt
Check-Exit
Push-Location -LiteralPath frontend
try { npm.cmd ci; Check-Exit; npm.cmd run build; Check-Exit } finally { Pop-Location }
if ($Model) { & "$PSScriptRoot\install-model.ps1" }
Write-Host 'Ready. Run .\scripts\start.ps1'
