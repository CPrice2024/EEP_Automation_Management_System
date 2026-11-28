$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Backend Python not found: $python" }
$patcher = Join-Path $PSScriptRoot 'apply_stage11.py'
& $python $patcher $root
if ($LASTEXITCODE -ne 0) { throw 'Stage 11 patch was not applied. Existing files were preserved if validation failed.' }
Write-Host 'Stage 11 installation complete.' -ForegroundColor Green
