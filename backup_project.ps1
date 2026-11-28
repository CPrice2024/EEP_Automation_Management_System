# Run with FastAPI stopped to ensure a consistent source backup. SQLite online backup supported.
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw 'Backend Python not found' }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$dest = Join-Path $root "backups\production_$stamp"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item (Join-Path $root 'backend\main.py') $dest -ErrorAction Stop
foreach ($f in @('frontend\src\App.tsx','frontend\package.json')) { $src=Join-Path $root $f; if (Test-Path $src) { Copy-Item $src $dest } }
$db = Join-Path $root 'backend\eep_sems.db'
if (-not (Test-Path $db)) { throw 'SQLite database missing: backup incomplete' }
# Pipe Python source via stdin: avoids PowerShell nested-quote bug from earlier installers.
$env:EEP_DB_SRC=$db
$env:EEP_DB_DEST=(Join-Path $dest 'eep_sems.db')
@'
import os, sqlite3
s=sqlite3.connect(os.environ['EEP_DB_SRC'])
d=sqlite3.connect(os.environ['EEP_DB_DEST'])
s.backup(d)
result=d.execute('PRAGMA integrity_check').fetchone()[0]
d.close();s.close()
if result != 'ok':raise RuntimeError('Backup integrity_check failed: '+str(result))
print('SQLite backup integrity: ok')
'@ | & $py -
if ($LASTEXITCODE -ne 0) { throw 'Database backup failed' }
Write-Host "Backup created at $dest" -ForegroundColor Green
