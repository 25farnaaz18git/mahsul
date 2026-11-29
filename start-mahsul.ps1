$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "Backend"
$FrontendDir = Join-Path $Root "frontend"
$PidFile = Join-Path $Root ".mahsul-pids.json"
$LogDir = Join-Path $Root ".mahsul-logs"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

Write-Host "=== maḥṣūl (محصول) Full-Stack Startup ===" -ForegroundColor Green

# 1. Check required files & environments
$BackendPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $BackendPython)) {
    throw "Missing Python virtualenv at $BackendPython"
}
if (-not (Test-Path (Join-Path $BackendDir ".env"))) {
    throw "Missing Backend\.env configuration file"
}
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    throw "Missing frontend\node_modules. Run 'npm install' inside frontend\ first."
}
if (-not (Test-Path (Join-Path $FrontendDir ".env"))) {
    "VITE_API_BASE_URL=http://127.0.0.1:8000" | Set-Content -Path (Join-Path $FrontendDir ".env") -Encoding UTF8
}

# 2. Check PostgreSQL availability via Backend config
Write-Host "Checking PostgreSQL (mahsul_db)..." -ForegroundColor Cyan
& $BackendPython -c "import sys; sys.path.insert(0, r'$BackendDir'); from app import create_app; from app.database.connection import db; from sqlalchemy import text; app = create_app(); app.app_context().push(); db.session.execute(text('SELECT 1')); print('PostgreSQL OK')"
if ($LASTEXITCODE -ne 0) {
    throw "PostgreSQL (mahsul_db) is not reachable. Start PostgreSQL and verify Backend\.env DATABASE_URL."
}

$pids = @{}
if (Test-Path $PidFile) {
    try { $pids = Get-Content $PidFile -Raw | ConvertFrom-Json -AsHashtable } catch { $pids = @{} }
}

function Test-PortListening([int]$Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return [bool]$conn
}

# 3. Start Flask Backend (127.0.0.1:8000)
if (Test-PortListening 8000) {
    Write-Host "Backend already listening on http://127.0.0.1:8000 (skipping duplicate launch)." -ForegroundColor Yellow
} else {
    Write-Host "Starting Flask backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
    $beOut = Join-Path $LogDir "backend.out.log"
    $beErr = Join-Path $LogDir "backend.err.log"
    $beProc = Start-Process -FilePath $BackendPython `
        -ArgumentList "run.py" `
        -WorkingDirectory $BackendDir `
        -RedirectStandardOutput $beOut `
        -RedirectStandardError $beErr `
        -WindowStyle Hidden `
        -PassThru
    $pids["backend_pid"] = $beProc.Id
}

# Wait for backend health
$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ready" -TimeoutSec 2
        if ($resp.status -eq "ready") {
            $healthy = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $healthy) {
    throw "Backend failed health check at http://127.0.0.1:8000/ready. Check $LogDir\backend.err.log"
}
Write-Host "Backend ready: http://127.0.0.1:8000" -ForegroundColor Green

# 4. Start Vite Frontend (localhost:5173)
if (Test-PortListening 5173) {
    Write-Host "Frontend already listening on http://localhost:5173 (skipping duplicate launch)." -ForegroundColor Yellow
} else {
    Write-Host "Starting Vite frontend on http://localhost:5173 ..." -ForegroundColor Cyan
    $feOut = Join-Path $LogDir "frontend.out.log"
    $feErr = Join-Path $LogDir "frontend.err.log"
    $feProc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev", "--", "--host", "localhost", "--port", "5173" `
        -WorkingDirectory $FrontendDir `
        -RedirectStandardOutput $feOut `
        -RedirectStandardError $feErr `
        -WindowStyle Hidden `
        -PassThru
    $pids["frontend_pid"] = $feProc.Id
}

$feReady = $false
for ($i = 0; $i -lt 20; $i++) {
    if (Test-PortListening 5173) {
        $feReady = $true
        break
    }
    Start-Sleep -Milliseconds 500
}
if (-not $feReady) {
    throw "Frontend did not start on port 5173. Check $LogDir\frontend.err.log"
}

$pids | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "maḥṣūl is running!" -ForegroundColor Green
Write-Host "  Frontend: http://localhost:5173" -ForegroundColor White
Write-Host "  Backend:  http://127.0.0.1:8000" -ForegroundColor White
Write-Host "  Stop:     .\stop-mahsul.ps1" -ForegroundColor Gray
