param([string]$Origin = '')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run setup.ps1 first.' }
if ($Origin) { & $python -m deskpilot --origin $Origin } else { & $python -m deskpilot }
