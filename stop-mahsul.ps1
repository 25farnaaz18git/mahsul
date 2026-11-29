$ErrorActionPreference = "SilentlyContinue"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root ".mahsul-pids.json"

Write-Host "=== Stopping maḥṣūl Application Processes ===" -ForegroundColor Yellow

if (-not (Test-Path $PidFile)) {
    Write-Host "No .mahsul-pids.json found. Nothing started by start-mahsul.ps1 to stop." -ForegroundColor Gray
    exit 0
}

$pids = Get-Content $PidFile -Raw | ConvertFrom-Json

foreach ($key in @("frontend_pid", "backend_pid")) {
    $procId = $pids.$key
    if ($procId) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "Stopping $key (PID $procId)..." -ForegroundColor Cyan
            & taskkill /PID $procId /T /F | Out-Null
        }
    }
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Stopped maḥṣūl frontend and backend processes (PostgreSQL left untouched)." -ForegroundColor Green
