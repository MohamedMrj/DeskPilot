# DeskPilot v0.1.0 — Windows + iPhone starter

DeskPilot is a local-first personal PC remote. This is source code, not a finished production release or signed executable. No cloud API keys, Node.js, Docker or Mac required. Python 3.12 is the recommended compatibility baseline; other Python versions have not been tested with the Windows dependencies.

## Setup (Windows 11)

Open PowerShell in the project folder. Use the existing `.venv`; if it is missing, `setup.ps1` uses the centralized Python 3.12 SDK, or accepts `-Python 'C:\path\to\python.exe'`. Do not use an administrator terminal.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

The first command reuses a healthy `.venv` or creates one if absent, then installs project dependencies. Add `-Dev` for test dependencies. The second runs the companion in your interactive Windows session, listening ONLY on 127.0.0.1:8765. The execution policy override applies only to these individual PowerShell processes. Open http://127.0.0.1:8765 on the PC, choose **New pairing code** from the tray icon (tray mode no longer prints the code to the console, so logs are safe to share; `--headless` still prints it) and enter it, and test cursor/keyboard in a blank Notepad document. Use the tray icon for a new code, QR link, config folder, revocation and exit. Close the PC test web app before connecting an iPhone: only one controller can be active at a time.

## iPhone access, at home or away (recommended)

**M1 readiness:** The following is a proposed setup, not an approved or tested deployment. Resolve the blockers in [docs/SECURITY.md](docs/SECURITY.md) before exposing the service to a phone. Installation and networking changes require your approval. See [docs/CONNECTIVITY.md](docs/CONNECTIVITY.md).

### Simplest way (three steps)

1. Install Tailscale on the PC and the iPhone and sign in to the same account on both (one time). In the Tailscale admin console, enable MagicDNS and HTTPS certificates (one time).
2. Run the one-step script. It finds your private address, sets up private Tailscale Serve (not Funnel), starts DeskPilot and opens a QR code:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-phone.ps1
```

3. Scan the QR with the iPhone camera, open the link, tap **Pair device**. Add `-DryRun` to the command to only check your Tailscale setup first; it changes nothing. The script does change Tailscale's Serve configuration (the same step as the manual instructions below) and keeps it after DeskPilot exits; `tailscale serve status` shows it and `tailscale serve reset` clears all Serve settings on this PC.

The manual steps below do the same thing in more detail.

Use Tailscale private Serve (NOT Funnel), which provides HTTPS over the private tailnet. Free personal tier is available at the time of writing, subject to provider terms. Tailscale is optional for PC-local testing but required for phone connectivity in this starter. A custom LAN HTTPS transport independent of a provider is a future task. No router port forwarding, no public tunnels, no firewall changes.

1. Install Tailscale on Windows and iPhone and sign in to the same personal tailnet. Keep the PC on and logged in. Use a restrictive tailnet policy; authorize only your own intended devices.
2. Start the companion with `start.ps1` if it is not already running. In another PowerShell terminal run:

```powershell
tailscale serve --bg http://127.0.0.1:8765
```

Follow any Tailscale HTTPS setup prompts. Copy the exact HTTPS URL printed (no trailing slash). Exit DeskPilot from the tray, then restart it with your actual URL:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Origin 'https://YOUR-PC.YOUR-TAILNET.ts.net'
```

3. On iPhone, connect Tailscale, open that HTTPS URL in Safari, use Share > Add to Home Screen > Open as Web App (where offered). Open the installed app and enter a fresh one-time code from the PC tray/console. If you paired in Safari before installing, the home-screen app may need its own pairing. Easiest: right-click the tray icon, choose **Pair phone with QR**, scan the image with the iPhone camera, open the link in Safari and tap **Pair device**. The QR contains a one-time ticket that expires after five minutes and works once; show it only on your own screen and close the image afterwards. It needs the HTTPS origin above. Alternatively choose **New pairing code** and type the code. Manual entry of the HTTPS URL is the fallback. Raw LAN IP access is deliberately not enabled.
4. Test basic controls while sitting next to your computer. Test cellular connectivity only after verifying local behavior.
5. Optional Windows startup, after testing (replace URL with your actual URL):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\startup.ps1 -Origin 'https://YOUR-PC.YOUR-TAILNET.ts.net'
```

Remove startup with `powershell -NoProfile -ExecutionPolicy Bypass -File .\startup.ps1 -Remove`. Stop private Serve with `tailscale serve reset` only if you intend to reset this machine's Serve configuration (may affect other Serve mappings). Check `tailscale serve status` first. Do not use Tailscale Funnel. See https://tailscale.com/docs/features/tailscale-serve and https://tailscale.com/docs/reference/tailscale-cli/serve.

## Local configuration

`%LOCALAPPDATA%\DeskPilot\config.json` is created at first start. Exit the companion before editing; changes take effect after restart. Example:

```json
{
  "launcher": {"Notepad": "C:\\Windows\\System32\\notepad.exe"},
  "power": false,
  "clipboard": false,
  "screen": false,
  "files": false,
  "windows": false
}
```

The `windows` setting enables the app switcher, which lists the titles of your open windows to a granted device. Sensitive capabilities require both a local PC setting and an individual device grant. Exit DeskPilot, change the relevant `false` to `true` in the PC configuration, and restart. In the tray choose **Refresh device list**, then **Device permissions**, the device, the capability, and **Grant**; refresh the list again after the notification. New and previously paired devices have no sensitive grants until explicitly approved. Removing a grant does not require restarting. Headless mode has no permission-management interface; use tray mode to manage device grants. Launcher accepts only locally configured existing absolute .exe paths, without arguments or shell commands. Power actions require a phone confirmation and short-lived single-use nonce, but do not require local PC confirmation once enabled. Save open work before testing shutdown/restart. Clipboard is manual, not continuously synchronized. File transfer only exposes `%LOCALAPPDATA%\DeskPilot\transfers` (25 MiB per file, a 250 MiB folder quota for uploads, one concurrent upload, no overwrite and conservative filename rules). The quota does not prevent local programs from adding files concurrently. Keep file transfer disabled pending the security review; see `docs/SECURITY.md`. Screen preview sends repeated JPEG images of the primary screen at roughly 2 fps or less, not a video stream; it requires an active paired session and explicit start, and displays a PC indicator while active. Physical verification remains outstanding. GPU readings are optional NVIDIA utilization/temperature, not CPU temperatures; unavailable readings show N/A. No data telemetry or command-content logs.

Uploads also time out after 15 seconds without data or 120 seconds total; slow transfers may fail and these values have not been validated on mobile networks.

## Security and known limitations

In **Keys**, text in the draft is local to the phone until sent. A matching server acknowledgement clears the unchanged draft; this confirms the adapter returned, not that the intended Windows application accepted it. If delivery is uncertain, check the target and confirm before retrying. Empty-draft native Backspace/Delete are forwarded when the browser reports them; the adjacent PC key buttons are available when it does not. Live typing remains experimental; use draft mode for autocorrect, composition or dictation until validated on the actual device.

- Loopback binding + exact HTTPS origin allowlist + private VPN + pairing. One-time six-digit code expires after five minutes, five attempts per five minutes; restart if blocked. Tokens expire 30 days after pairing and are stored hashed on PC and in web app localStorage on phone. Pair again after expiry. Revoke all via tray or unpair closes the matching active session and releases held inputs. Forgetting locally without contacting the PC does not revoke the server token.
- Authenticated remote input can be as powerful as your normal logged-in user. Only pair trusted devices. No admin, arbitrary shell API, public relay or Windows lock-screen/UAC bypass. Do not deploy on an employer's PC without approval. Use on personally authorized machines only.
- One active controller at a time; mouse held buttons released on socket termination; idle socket timeout 20 seconds and client heartbeat 5 seconds. iOS foreground only, no background-control promise. Do not rely on this as an emergency control system.
- The tray has Pause remote input and Resume remote input. Pause disconnects the controller and blocks reconnection until resumed; it resets on server restart and does not block authenticated HTTP file transfers. Exit stops the server. Physical tray testing is still pending.
- To revoke one paired device, choose **Refresh device list** in the tray, then select it under **Revoke a device**. A notification reports success or failure; refresh the list again after a change. The tray UI has not yet been physically verified.
- Bluetooth and native haptics are not implemented. Air mouse and live text/IME/dictation are experimental. Touchpad gestures (pinch, three-finger swipe, edge scroll, long-press right click) are new and simulated-test only. Virtual mouse mode uses the shared relative touchpad and button controls rather than a separate physical mouse layout. Profiles are presets, not yet individually editable. Button and tab reordering is text-based; richer customization is planned. Browser/media seek are app-dependent keyboard shortcuts. Multi-monitor video, true low-latency streaming, discovery via mDNS, packaged installer and signed update delivery are not implemented. No automatic public hosting.
- This project has not undergone security review, performance benchmarks, dependency audit or actual Windows/iOS testing. Do not distribute to strangers or expose on the public internet as-is.

## Portable build (for sharing without Python)

After `setup.ps1`, run `.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt` once, then `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-portable.ps1`. The result is `dist\DeskPilot\DeskPilot.exe` with its folder (unsigned; Windows SmartScreen and some antivirus tools may warn because the app injects keyboard and mouse input). Zip the whole folder to share it. This build has not yet been run live or tested on another PC, and there is no installer yet.

## Development and test

Backend modules: `deskpilot/server.py` (protocol, validation, authentication, optional features), `deskpilot/core.py` (Windows adapter), `deskpilot/__main__.py` (tray and launch). Frontend: `deskpilot/web/` (HTML, CSS, JS, manifest, service worker). Service worker deliberately does not cache private data or API responses.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use a fake adapter and do not send real PC commands. See `docs/STATUS.md` for current Windows test results and `docs/ROADMAP.md` for release gates.

## Git

```powershell
git init
git add .
git commit -m "Initial DeskPilot starter"
```

Create a private GitHub repository yourself and add its remote. No repo has been created or pushed. Decide a license before public distribution. Never commit device tokens, local settings or certificates.
