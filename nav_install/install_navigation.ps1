$ErrorActionPreference = 'Stop'
# This installer lives in <project>\nav_install; project root is its parent.
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonScript = Join-Path $PSScriptRoot 'apply_navigation.py'
$pythonExe = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
if (!(Test-Path $pythonScript)) { throw "Missing navigation patcher: $pythonScript" }
if (!(Test-Path (Join-Path $projectRoot 'frontend\src\App.tsx'))) { throw "Project root not found at $projectRoot" }
if (!(Test-Path $pythonExe)) {
  $python = Get-Command python -ErrorAction SilentlyContinue
  if ($python) { $pythonExe = $python.Source }
  else { throw 'Python not found in backend virtual environment or PATH' }
}
Write-Host "Project root: $projectRoot"
& $pythonExe $pythonScript $projectRoot
if ($LASTEXITCODE -ne 0) { throw 'Navigation installation stopped. Read the diagnostic above.' }
Write-Host 'Navigation installed. Run npm run dev from frontend folder.' -ForegroundColor Green
