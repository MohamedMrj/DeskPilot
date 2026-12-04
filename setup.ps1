param([string]$Python = 'C:\Development\SDKs\Python\cpython-3.12.16-windows-x86_64-none\python.exe', [switch]$Dev)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .venv\Scripts\python.exe)) {
    if (Test-Path .venv) { throw 'An incomplete .venv exists. Inspect it before repairing; setup will not overwrite it.' }
    if (-not (Test-Path -LiteralPath $Python)) { throw "Python not found: $Python. Supply -Python with the path to Python 3.12." }
    & $Python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'The specified interpreter must be Python 3.12.' }
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
}
& .\.venv\Scripts\python.exe -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.prefix != sys.base_prefix else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Existing .venv is not a working Python 3.12 virtual environment; inspect it before proceeding.' }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
if ($Dev) {
    & .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'Development dependency installation failed' }
}
Write-Host 'Setup complete. Run .\start.ps1 for local testing.'
