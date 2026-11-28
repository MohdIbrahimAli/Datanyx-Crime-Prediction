# Set up a fresh checkout: Python venv, Python packages, frontend packages. Safe to re-run.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$venvPython = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    Write-Host 'Creating .venv ...'
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'python -m venv failed. Is Python 3.12+ installed and on PATH?' }
} else {
    Write-Host '.venv already exists, keeping it.'
}

Write-Host 'Installing Python requirements ...'
& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }

Write-Host 'Installing frontend packages ...'
if (Test-Path (Join-Path $root 'frontend\package-lock.json')) {
    npm --prefix frontend ci
} else {
    npm --prefix frontend install
}
if ($LASTEXITCODE -ne 0) { throw 'npm install failed. Is Node 20+ installed?' }

if (-not (Test-Path (Join-Path $root '.env'))) {
    Write-Host 'Tip: copy .env.example to .env if you need to change any setting.'
}

Write-Host ''
Write-Host 'Setup done. Next steps:'
Write-Host '  1. scripts\dev.ps1     start the API (port 8000) and web app (port 5173)'
Write-Host '  2. scripts\check.ps1   run tests, lint and build before a PR'
Write-Host '  Database: the API builds data\app.db on first start. To rebuild it by hand:'
Write-Host '     .venv\Scripts\python -m backend.database.seed'
