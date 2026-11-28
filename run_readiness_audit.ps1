$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = Join-Path $root 'backend\.venv\Scripts\python.exe'
$auditor = Join-Path $root 'security_ready\audit.py'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw "Python venv not found: $pythonExe" }
if (-not (Test-Path -LiteralPath $auditor)) { throw "Audit script missing: $auditor" }
$out = Join-Path $root 'security_audit_output'
& $pythonExe $auditor $root $out
if ($LASTEXITCODE -ne 0) { throw 'Audit did not complete' }
Write-Host "Reports saved to $out" -ForegroundColor Green
