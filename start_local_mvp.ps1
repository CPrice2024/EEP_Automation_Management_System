param([ValidateRange(1,65535)][int]$Port = 8443)

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$python = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
$frontend = Join-Path $projectRoot 'frontend'
$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
$openssl = Get-Command openssl.exe -ErrorAction SilentlyContinue
if (-not $openssl) {
    foreach ($candidate in @('C:\Program Files\Git\usr\bin\openssl.exe', 'C:\Program Files\Git\mingw64\bin\openssl.exe')) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $openssl = Get-Item -LiteralPath $candidate; break }
    }
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Backend virtual environment not found: backend\.venv. Restore the project virtual environment first.' }
if (-not $npm -or -not (Test-Path -LiteralPath (Join-Path $frontend 'node_modules\vite'))) { throw 'Frontend dependencies not found. Open a terminal in frontend and run npm.cmd install.' }
if (-not $openssl) { throw 'OpenSSL not found. Install Git for Windows or provide OpenSSL on your PATH.' }
$opensslPath = if ($openssl.Source) { $openssl.Source } else { $openssl.FullName }
$oldPythonPath = $env:PYTHONPATH
$oldStage = $env:VITE_EEP_STAGE2
try {
    $env:PYTHONPATH = (Join-Path $projectRoot 'backend') + ';' + (Join-Path $projectRoot 'auth_test_deps')
    & $python -c 'import fastapi, uvicorn, argon2'
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependencies are missing. Check the project virtual environment and authentication dependencies.' }
    $env:VITE_EEP_STAGE2 = '1'
    Push-Location $frontend
    try {
        & $npm.Source run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. See the messages above.' }
    } finally { Pop-Location }
    & $python -B -m local_auth.preview_launcher --frontend (Join-Path $frontend 'dist') --openssl $opensslPath --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'Local preview stopped with an error. See the messages above.' }
} finally {
    $env:PYTHONPATH = $oldPythonPath
    $env:VITE_EEP_STAGE2 = $oldStage
}
