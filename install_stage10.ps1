$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$back = Join-Path $root 'backend\main.py'
$front = Join-Path $root 'frontend\src\App.tsx'
$module = Join-Path $root 'backend\stage10_dispatch.py'
$component = Join-Path $root 'frontend\src\DispatchControl.tsx'
if (!(Test-Path $back) -or !(Test-Path $front) -or !(Test-Path $module) -or !(Test-Path $component)) { throw 'Required project source or Stage 10 file missing.' }
$b = [System.IO.File]::ReadAllText($back)
$f = [System.IO.File]::ReadAllText($front)
if (!$b.Contains('app = FastAPI(')) { throw 'Backend app declaration not recognized. No changes made.' }
if (!$f.Contains('<AcceptanceWorkspace />')) { throw 'Expected Stage 9 frontend anchor missing. No changes made.' }
if (!$f.Contains("import AcceptanceWorkspace from './AcceptanceWorkspace'")) { throw 'Expected App.tsx import missing. No changes made.' }
$timestamp = Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item $back (Join-Path $root "backend\main_before_stage10_$timestamp.py")
Copy-Item $front (Join-Path $root "frontend\src\App_before_stage10_$timestamp.tsx.bak")
$db = Join-Path $root 'backend\eep_sems.db'
if (Test-Path $db) {
    $py = Join-Path $root 'backend\.venv\Scripts\python.exe'
    if (!(Test-Path $py)) { throw 'Python venv missing: cannot safely back up the DB.' }
    $env:EEP_SEMS_STAGE10_DB = $db
    $env:EEP_SEMS_STAGE10_DB_BACKUP = Join-Path $root "backend\eep_sems_before_stage10_$timestamp.db"
    $backupCode = @'
import os
import sqlite3
source = sqlite3.connect(os.environ["EEP_SEMS_STAGE10_DB"])
target = sqlite3.connect(os.environ["EEP_SEMS_STAGE10_DB_BACKUP"])
try:
    source.backup(target)
finally:
    target.close()
    source.close()
print("SQLite backup complete")
'@
    $backupCode | & $py -
    if ($LASTEXITCODE -ne 0) { throw 'SQLite backup failed. No source changes made.' }
}
if (!$b.Contains('app.include_router(stage10_router)')) {
    $b += "`r`nfrom stage10_dispatch import router as stage10_router`r`napp.include_router(stage10_router)`r`n"
}
if (!$f.Contains("import DispatchControl from './DispatchControl'")) {
    $f = "import DispatchControl from './DispatchControl'`r`n" + $f
}
if (!$f.Contains('<DispatchControl />')) {
    $f = $f.Replace('<AcceptanceWorkspace />','<AcceptanceWorkspace />' + "`r`n        " + '<DispatchControl />')
}
if (!$f.Contains('href="#dispatch-control"')) {
    $f = $f.Replace('<div className="sidebar-bottom">', '<a className="nav-link" href="#dispatch-control">Surveyor dispatch</a>' + "`r`n        " + '<div className="sidebar-bottom">')
}
[System.IO.File]::WriteAllText($back, $b, [System.Text.UTF8Encoding]::new($false))
[System.IO.File]::WriteAllText($front, $f, [System.Text.UTF8Encoding]::new($false))
Write-Host "Stage 10 installed. Backups dated $timestamp" -ForegroundColor Green
Write-Host 'DEMO ONLY. Set $env:STAGE10_DEMO_WRITES="1" before starting FastAPI if you wish to test assignment actions.' -ForegroundColor Yellow
