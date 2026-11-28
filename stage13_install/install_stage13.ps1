$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$main = Join-Path $root 'backend\main.py'
$mod = Join-Path $root 'backend\stage13_response.py'
if (-not (Test-Path $python)) { throw "Missing Python: $python" }
if (-not (Test-Path $main) -or -not (Test-Path $mod)) { throw 'Missing backend files; extract ZIP at project root' }
$s = Get-Content $main -Raw
if ($s -notmatch 'stage10_dispatch' -or $s -notmatch 'stage12_routing') { throw 'Stage 10 and Stage 12 routers not found. No edits made.' }
# Check frontend patches first; standalone patcher backs up the frontend.
$app = Join-Path $root 'frontend\src\App.tsx'
if (-not (Test-Path $app)) { throw 'Missing App.tsx. No edits made.' }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item $main "$main.stage13_$stamp.bak" -Force
& $python (Join-Path $PSScriptRoot 'apply_stage13.py') $root
if ($LASTEXITCODE -ne 0) { throw 'Frontend not modified; backend main.py not modified.' }
if ($s -notmatch 'stage13_response') {
 Add-Content -Path $main -Value "`n# EEP_STAGE13_RESPONSE_MONITORING`nfrom stage13_response import router as stage13_router`napp.include_router(stage13_router)`n"
}
Write-Host 'Stage 13 installed. Restart FastAPI and Vite.' -ForegroundColor Green
