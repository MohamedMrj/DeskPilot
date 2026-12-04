# One-step start for phone use: finds your private Tailscale HTTPS address, makes sure
# Tailscale Serve (private, NOT Funnel) points at DeskPilot, starts DeskPilot and shows the pairing QR.
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File .\start-phone.ps1
# Add -DryRun to only check Tailscale and show what would happen; nothing is changed or started.
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run setup.ps1 first.' }
$ts = (Get-Command tailscale -ErrorAction SilentlyContinue).Source
if (-not $ts -and (Test-Path 'C:\Program Files\Tailscale\tailscale.exe')) { $ts = 'C:\Program Files\Tailscale\tailscale.exe' }
if (-not $ts) { throw 'Tailscale was not found. Install it from tailscale.com on the PC and the iPhone, sign in to the same account on both, then run this again.' }
$status = & $ts status --json | ConvertFrom-Json
if ($status.BackendState -ne 'Running') { throw 'Tailscale is not connected. Open Tailscale, sign in, then run this again.' }
$name = "$($status.Self.DNSName)".TrimEnd('.')
if (-not $name) { throw 'No Tailscale HTTPS name. In the Tailscale admin console enable MagicDNS and HTTPS certificates, then run this again.' }
$origin = "https://$name"
if ($DryRun) { Write-Host "Dry run OK. DeskPilot would use $origin (private Tailscale Serve, no Funnel). Nothing was changed."; return }
Write-Host 'Setting up private Tailscale Serve for DeskPilot (this is not public Funnel)...'
& $ts serve --bg http://127.0.0.1:8765
if ($LASTEXITCODE -ne 0) { throw 'Tailscale Serve failed. Follow any link it printed (enable HTTPS), then run this again.' }
Write-Host 'Starting DeskPilot. A QR code will open: scan it with the iPhone camera within 5 minutes, then tap Pair.'
& $python -m deskpilot --origin $origin --show-qr
