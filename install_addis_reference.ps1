$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'backend'
$main = Join-Path $backend 'main.py'
$db = Join-Path $backend 'addis_power_reference.db'
$mod = Join-Path $backend 'addis_reference_api.py'
if (!(Test-Path $main)) { throw "Cannot locate backend/main.py at $main" }
if (!(Test-Path $db) -or !(Test-Path $mod)) { throw 'Incomplete archive: missing reference DB or API' }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item $main "$main.before_addis_reference_$stamp.bak" -Force
$txt = Get-Content $main -Raw
if ($txt -notmatch 'include_router\(addis_reference_router\)') {
    Add-Content -Path $main -Value "`n# Read-only Addis reference dataset (NOT authoritative)`nfrom addis_reference_api import router as addis_reference_router`napp.include_router(addis_reference_router)`n"
    Write-Host 'API router registered' -ForegroundColor Green
} else { Write-Host 'Router already registered; no duplicate changes' }
Write-Host 'Reference data installed. Main DB and source submissions unchanged.' -ForegroundColor Green
