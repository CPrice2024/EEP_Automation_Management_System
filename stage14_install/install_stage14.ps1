$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$main = Join-Path $root 'backend\main.py'
$module = Join-Path $root 'backend\stage14_fieldmap.py'
if (-not (Test-Path $python)) { throw "Backend Python environment not found: $python" }
if (-not (Test-Path $main) -or -not (Test-Path $module)) { throw 'Missing backend files; extract ZIP into project root.' }
$s = Get-Content -LiteralPath $main -Raw
if ($s -notmatch 'stage10_dispatch' -or $s -notmatch 'stage13_response') { throw 'Stage 10/13 routers missing; nothing changed.' }
& $python (Join-Path $PSScriptRoot 'apply_stage14.py') $root
if ($LASTEXITCODE -ne 0) { throw 'Frontend compatibility check failed; backend main.py was not changed.' }
if ($s -notmatch 'from stage14_fieldmap import') {
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    Copy-Item -LiteralPath $main -Destination "$main.stage14_$stamp.bak"
    Add-Content -LiteralPath $main -Value "`n# EEP_STAGE14_FIELD_OPERATIONS`nfrom stage14_fieldmap import router as stage14_router`napp.include_router(stage14_router)`n"
}
Write-Host 'Stage 14 installed. Restart FastAPI and Vite. Check /api/field-operations/status.' -ForegroundColor Green
