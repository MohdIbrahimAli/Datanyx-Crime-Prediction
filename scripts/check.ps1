# Run every check before a PR: tests, ruff, frontend lint, frontend build, attribution scan.
# Exits non-zero if any check fails. Windows PowerShell 5.1 compatible.
$ErrorActionPreference = 'Continue'

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$results = New-Object System.Collections.ArrayList

function Add-Result([string]$Name, [string]$Status) {
    [void]$results.Add([pscustomobject]@{ Check = $Name; Status = $Status })
}

function Step([string]$Name) {
    Write-Host ''
    Write-Host "=== $Name ===" -ForegroundColor Cyan
}

$py = Join-Path $root '.venv\Scripts\python.exe'
$ruff = Join-Path $root '.venv\Scripts\ruff.exe'

# 1. pytest
Step 'pytest'
if (Test-Path $py) {
    & $py -m pytest -q
    if ($LASTEXITCODE -eq 0) { Add-Result 'pytest' 'PASS' } else { Add-Result 'pytest' 'FAIL' }
} else {
    Write-Warning 'No .venv found. Run scripts\setup.ps1'
    Add-Result 'pytest' 'FAIL'
}

# 2. ruff
Step 'ruff'
if (Test-Path $ruff) {
    & $ruff check --line-length 100 backend tests scripts
    if ($LASTEXITCODE -eq 0) { Add-Result 'ruff' 'PASS' } else { Add-Result 'ruff' 'FAIL' }
} else {
    Write-Warning 'ruff not installed: pip install ruff'
    Add-Result 'ruff' 'SKIPPED'
}

# 3. frontend lint
Step 'frontend lint'
npm --prefix frontend run lint
if ($LASTEXITCODE -eq 0) { Add-Result 'frontend lint' 'PASS' } else { Add-Result 'frontend lint' 'FAIL' }

# 4. frontend build
Step 'frontend build'
npm --prefix frontend run build
if ($LASTEXITCODE -eq 0) { Add-Result 'frontend build' 'PASS' } else { Add-Result 'frontend build' 'FAIL' }

# 5. attribution scan (tracked files + last 20 commit messages)
# Patterns are split so this file does not match itself; it is also excluded from the search.
Step 'attribution scan'
$p1 = 'Co-Authored-By' + ': Claude'
$p2 = 'noreply@' + 'anthropic.com'
$p3 = 'Generated with ' + 'Claude'
$pattern = "$p1|$p2|$p3"
$scanOk = $true

$hits = git grep -n -I -E $pattern -- . ':!scripts/check.ps1'
if ($LASTEXITCODE -eq 0) {
    Write-Host 'Attribution found in tracked files:' -ForegroundColor Red
    $hits | ForEach-Object { Write-Host "  $_" }
    $scanOk = $false
} elseif ($LASTEXITCODE -gt 1) {
    Write-Warning 'git grep failed'
    $scanOk = $false
}

$log = git log -20 --format=%B
if ($LASTEXITCODE -ne 0) {
    Write-Warning 'git log failed'
    $scanOk = $false
} elseif (($log -join "`n") -match $pattern) {
    Write-Host 'Attribution found in the last 20 commit messages.' -ForegroundColor Red
    $scanOk = $false
}
if ($scanOk) { Add-Result 'attribution scan' 'PASS' } else { Add-Result 'attribution scan' 'FAIL' }

# Summary
Write-Host ''
Write-Host '=== Summary ===' -ForegroundColor Cyan
$results | Format-Table -AutoSize | Out-String | Write-Host

$failed = @($results | Where-Object { $_.Status -eq 'FAIL' })
if ($failed.Count -gt 0) {
    Write-Host "$($failed.Count) check(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host 'All checks passed (skipped checks are not failures).' -ForegroundColor Green
exit 0
