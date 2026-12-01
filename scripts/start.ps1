$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) { throw 'Run scripts/setup.ps1 first.' }
Write-Host 'AI Creative Studio: http://127.0.0.1:8000'
& '.\.venv\Scripts\python.exe' (Join-Path $PSScriptRoot 'studio_console.py') --start --open-browser
