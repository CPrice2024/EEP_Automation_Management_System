$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$python=Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Python executable missing: $python" }
$backend=Join-Path $root 'backend\main.py'
$mod=Join-Path $root 'backend\stage12_routing.py'
if (-not (Test-Path $backend) -or -not (Test-Path $mod)) { throw 'Stage 12 files missing: check ZIP extraction' }
# Validate prerequisites before edits
$source=Get-Content $backend -Raw
if ($source -notmatch 'stage10_dispatch' -or $source -notmatch 'stage9_acceptance') { throw 'Stage 9 / Stage 10 routers were not detected in main.py. Stop and verify earlier stages.' }
$stamp=Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item $backend "$backend.stage12_$stamp.bak"
if ($source -notmatch 'stage12_routing') {
 Add-Content -Path $backend -Value "`n# EEP_STAGE12_QC_ROUTING`nfrom stage12_routing import router as stage12_router`napp.include_router(stage12_router)`n"
}
& $python (Join-Path $PSScriptRoot 'apply_stage12.py') $root
if ($LASTEXITCODE -ne 0) { throw 'Frontend patch failed. Backend main.py backup was created; restore if desired.' }
Write-Host 'Stage 12 installed. Restart FastAPI and Vite.' -ForegroundColor Green
