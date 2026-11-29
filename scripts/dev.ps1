# Start the API and the web app, each in its own PowerShell window.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    throw 'No .venv found. Run scripts\setup.ps1 first.'
}

$apiCmd = "Set-Location '$root'; & '$venvPython' -m uvicorn backend.main:app --reload --port 8000"
$webCmd = "Set-Location '$root'; npm --prefix frontend run dev -- --port 5173"

Start-Process powershell -ArgumentList '-NoExit', '-Command', $apiCmd
Start-Process powershell -ArgumentList '-NoExit', '-Command', $webCmd

Write-Host 'Started two windows.'
Write-Host '  API:  http://127.0.0.1:8000   (docs: http://127.0.0.1:8000/docs)'
Write-Host '  Web:  http://localhost:5173'
Write-Host 'Close the windows to stop.'
