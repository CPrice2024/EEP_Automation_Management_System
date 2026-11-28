param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-z][a-z0-9_]{2,30}$')][string]$Namespace,
    [switch]$Initialize,
    [ValidateRange(1,65535)][int]$Port = 8443
)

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
if (-not (Test-Path -LiteralPath $python -PathType Leaf) -or -not $npm -or -not $openssl) {
    throw 'Python, npm, or OpenSSL is missing. Restore the local development dependencies.'
}
$opensslPath = if ($openssl.Source) { $openssl.Source } else { $openssl.FullName }
$oldPythonPath = $env:PYTHONPATH
$oldStage = $env:VITE_EEP_STAGE2
try {
    $env:PYTHONPATH = (Join-Path $projectRoot 'backend') + ';' + (Join-Path $projectRoot 'auth_test_deps')
    $env:VITE_EEP_STAGE2 = '1'
    Push-Location $frontend
    try {
        & $npm.Source run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
    $previewArgs = @('-B', '-m', 'atlas_test_launcher', '--namespace', $Namespace,
                     '--frontend', (Join-Path $frontend 'dist'), '--openssl', $opensslPath, '--port', "$Port")
    if ($Initialize) { $previewArgs += '--initialize' }
    & $python @previewArgs
    if ($LASTEXITCODE -ne 0) { throw 'Atlas test preview could not start. See the message above.' }
} finally {
    $env:PYTHONPATH = $oldPythonPath
    $env:VITE_EEP_STAGE2 = $oldStage
}
