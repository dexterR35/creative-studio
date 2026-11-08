$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
& "$projectRoot\.venv\Scripts\python.exe" "$PSScriptRoot\install_model.py"
if ($LASTEXITCODE -ne 0) { throw 'Model installation failed.' }
