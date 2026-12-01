$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Backend virtualenv not found at $VenvPython. Create it and install backend/requirements.txt first."
    exit 1
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    if (Test-Path "C:\Program Files\nodejs\npm.cmd") {
        $env:PATH = "C:\Program Files\nodejs;" + $env:PATH
    } elseif (Test-Path "$env:LOCALAPPDATA\nodejs\npm.cmd") {
        $env:PATH = "$env:LOCALAPPDATA\nodejs;" + $env:PATH
    } else {
        Write-Error "npm not found on PATH or standard Node.js install paths."
        exit 1
    }
}

Write-Host "Starting NeuroRoute Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru -NoNewWindow

Write-Host "Starting NeuroRoute Frontend (http://localhost:3000)..." -ForegroundColor Cyan
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $FrontendDir `
    -PassThru -NoNewWindow

Write-Host "NeuroRoute running. Press Ctrl+C to stop both processes." -ForegroundColor Green

try {
    while (-not $BackendProc.HasExited -and -not $FrontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
} finally {
    if (-not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
    if (-not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force }
}
