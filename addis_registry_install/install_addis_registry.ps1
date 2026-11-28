$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$patch = Join-Path $PSScriptRoot 'apply_addis_registry.py'
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$main = Join-Path $root 'backend\main.py'
$module = Join-Path $root 'backend\addis_reference_api.py'
$refDb = Join-Path $root 'backend\addis_power_reference.db'
if (!(Test-Path $python)) { throw "Backend Python missing: $python" }
if (!(Test-Path $main) -or !(Test-Path $module) -or !(Test-Path $refDb)) { throw 'Addis reference API/database missing. Install original Addis reference import first.' }
$source = Get-Content -LiteralPath $main -Raw
if ($source -notmatch 'addis_reference_router') { throw 'Addis reference router not found in backend/main.py. Run original reference importer first.' }
& $python $patch $root
if ($LASTEXITCODE -ne 0) { throw 'Frontend layout incompatible. No navigation changes applied. Share frontend/src/App.tsx for exact patch.' }
Write-Host 'Addis Registry frontend installed. Backend, SQLite, and ArcGIS left unchanged.' -ForegroundColor Green
