# Builds a portable DeskPilot folder (no installer, no admin rights, nothing outside this project is changed).
# Needs build tools in the project .venv: .\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
# Output: dist\DeskPilot\DeskPilot.exe (+ supporting files). Zip that folder to share it. Unsigned: Windows SmartScreen will warn.
param([string]$OutDir = (Join-Path $PSScriptRoot 'dist'), [string]$WorkDir = (Join-Path $PSScriptRoot 'build'))
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run setup.ps1 first.' }
& $python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller is missing. Run: .\.venv\Scripts\python.exe -m pip install -r requirements-build.txt' }
& $python tools\make_icons.py
& $python -m PyInstaller --noconfirm --clean --name DeskPilot --onedir --noconsole `
    --icon "$PSScriptRoot\tools\deskpilot.ico" `
    --distpath $OutDir --workpath $WorkDir --specpath $WorkDir `
    --paths $PSScriptRoot `
    --add-data "$PSScriptRoot\deskpilot\web;deskpilot\web" `
    --collect-submodules uvicorn --collect-submodules anyio --collect-submodules websockets `
    --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 --hidden-import pystray._win32 `
    "$PSScriptRoot\packaging\entry.py"
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Host "Built $OutDir\DeskPilot\DeskPilot.exe"
