$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw "Python virtual environment missing at $python" }
& $python (Join-Path $PSScriptRoot 'apply_reconciliation.py') $root
if ($LASTEXITCODE -ne 0) { throw 'Compatibility check failed. No new patch applied.' }
Write-Host 'Restart FastAPI and Vite to load the reconciliation workspace.' -ForegroundColor Green
