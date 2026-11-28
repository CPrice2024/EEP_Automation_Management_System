$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
$script = Join-Path $root 'production_ready\preflight.py'
if (-not (Test-Path $py)) { throw 'Python virtualenv not found in backend/.venv' }
if (-not (Test-Path $script)) { throw 'Extract production_ready folder into project root first' }
& $py $script $root
if ($LASTEXITCODE -ne 0) { throw 'Production preflight failed' }
