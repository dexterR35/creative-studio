# Starts the studio with password sign-in and opens a Cloudflare quick tunnel to it.
# Local use at http://127.0.0.1:8000 keeps working without a password.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

$cloudflared = Join-Path $projectRoot 'tools\cloudflared.exe'
$expectedHash = '86aee4017b26625cee8484c113558f48effa4cd47f7aa05fcf425604e5d2b23c'  # cloudflared 2026.10.0, windows-amd64
if (-not (Test-Path -LiteralPath $cloudflared)) { throw 'tools\cloudflared.exe is missing. Download cloudflared 2026.10.0 (windows-amd64) into the tools folder first.' }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $cloudflared).Hash.ToLower() -ne $expectedHash) { throw 'tools\cloudflared.exe does not match the published checksum. Delete it and download it again.' }
if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) { throw 'Run scripts/setup.ps1 first.' }

# One password per computer, kept in the private data folder (never committed).
$dataDir = if ($env:AICS_DATA_DIR) { $env:AICS_DATA_DIR } else { Join-Path $projectRoot 'AIStudioData' }
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
$passwordFile = Join-Path $dataDir 'tunnel-password.txt'
if (-not (Test-Path -LiteralPath $passwordFile)) {
  $chars = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'.ToCharArray()
  $bytes = New-Object byte[] 20; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] }) | Set-Content -LiteralPath $passwordFile -Encoding ascii -NoNewline
}
$env:AICS_TUNNEL_PASSWORD = (Get-Content -LiteralPath $passwordFile -Raw).Trim()

$server = Start-Process -FilePath '.\.venv\Scripts\python.exe' -ArgumentList '-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8000' -PassThru -NoNewWindow
try {
  # The user requested a visible interactive job console alongside the tunnel.
  Start-Process -FilePath (Join-Path $projectRoot 'Monitor Studio.cmd') -WorkingDirectory $projectRoot -WindowStyle Normal | Out-Null
  Write-Host ''
  Write-Host 'AI Creative Studio (local): http://127.0.0.1:8000'
  Write-Host "Tunnel password is saved in: $passwordFile"
  Write-Host 'Your public link (https://....trycloudflare.com) appears below in a few seconds.'
  Write-Host 'Keep this window open. Press Ctrl+C to stop the tunnel and the studio.'
  Write-Host ''
  & $cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8000
} finally {
  if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force }
}
