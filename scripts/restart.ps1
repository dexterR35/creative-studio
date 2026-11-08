param([switch]$CheckOnly, [switch]$NoConsole)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$interpreter = Join-Path $projectRoot '.venv\Scripts\python.exe'
$dataDir = if ($env:AICS_DATA_DIR) { $env:AICS_DATA_DIR } else { Join-Path $projectRoot 'AIStudioData' }
$expectedData = [IO.Path]::GetFullPath($dataDir).TrimEnd('\')
if (-not (Test-Path -LiteralPath $interpreter)) { throw 'The Studio Python environment is missing.' }
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend\dist\index.html'))) { throw 'The Studio interface has not been built.' }

$health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 5
if ($health.storage.TrimEnd('\') -ine $expectedData) { throw 'Port 8000 belongs to a different Studio data folder. Nothing was stopped.' }
$jobs = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/jobs' -TimeoutSec 5
if (@($jobs | Where-Object { $_.status -in @('queued', 'running', 'cancelling') }).Count) {
  throw 'Studio still has active jobs. Wait for them to finish, then run Restart Studio again.'
}
# Prompt expansion shares the GPU but is recorded separately from queued image jobs.
if ($health.analytics_version -ge 1) {
  $activity = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/analytics?period=all' -TimeoutSec 10
  if ($activity.summary.active -gt 0) {
    throw 'Studio still has active generation or prompt expansion. Wait for it to finish, then run Restart Studio again.'
  }
}
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort 8000)
if ($listeners.Count -ne 1 -or $listeners[0].LocalAddress -ne '127.0.0.1') { throw 'Unexpected process on port 8000. Nothing was stopped.' }
$server = Get-CimInstance Win32_Process -Filter "ProcessId = $($listeners[0].OwningProcess)"
$launcher = Get-CimInstance Win32_Process -Filter "ProcessId = $($server.ParentProcessId)"
if ($server.Name -ne 'python.exe' -or $server.CommandLine -notmatch '\buvicorn app\.main:app --app-dir backend --host 127\.0\.0\.1 --port 8000\b') {
  throw 'Port 8000 is not the expected Studio server. Nothing was stopped.'
}
if ($server.ExecutablePath -ine $interpreter -and $launcher.ExecutablePath -ine $interpreter) {
  throw 'The server is not running from this Studio installation. Nothing was stopped.'
}
$tunnels = @(Get-CimInstance Win32_Process -Filter "Name = 'cloudflared.exe'" | Where-Object {
  $_.ExecutablePath -ieq (Join-Path $projectRoot 'tools\cloudflared.exe') -and $_.CommandLine -match '--url http://127\.0\.0\.1:8000\b'
})
$passwordFile = Join-Path $dataDir 'tunnel-password.txt'
$savedPassword = if (Test-Path -LiteralPath $passwordFile) { (Get-Content -LiteralPath $passwordFile -Raw).Trim() } else { '' }
if ($tunnels.Count -and $savedPassword.Length -lt 8 -and $env:AICS_TUNNEL_PASSWORD.Length -lt 8) {
  throw 'The tunnel password is unavailable. Nothing was stopped.'
}
if ($CheckOnly) {
  Write-Host 'Ready to restart Studio: no active jobs; server and data folder verified.'
  Write-Host "The $($tunnels.Count) running Studio tunnel process(es) will be left untouched."
  exit 0
}

$oldPassword = $env:AICS_TUNNEL_PASSWORD
try {
  if ($savedPassword.Length -ge 8) { $env:AICS_TUNNEL_PASSWORD = $savedPassword }
  $logDir = Join-Path $dataDir 'logs'
  New-Item -ItemType Directory -Force -Path $logDir | Out-Null
  $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
  $errorLog = Join-Path $logDir "studio-$stamp.err.log"
  # Stop only the verified, idle Studio server. Cloudflare keeps its existing URL.
  Stop-Process -Id $server.ProcessId -Force
  $replacement = Start-Process -FilePath $interpreter -ArgumentList '-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8000' -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "studio-$stamp.out.log") -RedirectStandardError $errorLog -PassThru
  $ready = $false
  for ($attempt = 0; $attempt -lt 40; $attempt++) {
    Start-Sleep -Milliseconds 250
    if ($replacement.HasExited) { throw "Studio could not start. See $errorLog" }
    try { $status = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 2 } catch { continue }
    if ($status.status -eq 'ok' -and $status.video_settings_version -ge 1) { $ready = $true; break }
  }
  if (-not $ready) { throw "Studio has not become ready. See $errorLog" }
  Write-Host 'Studio restarted. The tunnel was left running.'
  Write-Host 'If the tunnel asks you to sign in again, use the same password.'
} finally {
  $env:AICS_TUNNEL_PASSWORD = $oldPassword
}
if (-not $NoConsole) { & $interpreter (Join-Path $PSScriptRoot 'studio_console.py') --attach }
