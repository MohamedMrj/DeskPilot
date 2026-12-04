param([string]$Origin = '', [switch]$Remove)
$ErrorActionPreference = 'Stop'
$startup = [Environment]::GetFolderPath('Startup')
$link = Join-Path $startup 'DeskPilot.lnk'
if ($Remove) { Remove-Item $link -ErrorAction SilentlyContinue; return }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run setup.ps1 first.' }
$argsText = '-m deskpilot'
if ($Origin) {
    if ($Origin -notmatch '^https://[a-zA-Z0-9.-]+(:[0-9]+)?$') { throw 'Invalid HTTPS origin' }
    $argsText += ' --origin ' + $Origin
}
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($link)
$s.TargetPath = $python; $s.Arguments = $argsText; $s.WorkingDirectory = $PSScriptRoot; $s.WindowStyle = 7; $s.Save()
Write-Host 'Startup enabled for your Windows user. No administrator privileges used.'
