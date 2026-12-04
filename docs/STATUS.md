# Status — 2026-12-04

M0 audit and M1 preparation completed to the extent possible without physical-device tests or network changes. M1 is not complete and private connectivity is not yet security-approved. See SECURITY.md for blocking findings.

User-reported prior verification: server startup, pairing, local WebSocket/UI tabs, and CPU/GPU/RAM/storage/temperature display. The audit independently inspected source and ran automated tests; it did not independently verify physical input or telemetry accuracy.

User reconfirmed local startup and pairing, then confirmed that the five-second delayed text control successfully typed into Notepad on the same PC. This verifies that specific local send-text path; Unicode, live typing, iPhone input and other Windows input behavior remain unverified. The timer cancels if the WebSocket disconnects; keep the browser visible when switching to the target.

2026-12-04: Windows 11, existing .venv Python 3.12.16, `python -m pytest -q`: 22 passed, 1 StarletteDeprecationWarning. Tests use fake input, capture and indicator adapters, including input pause/resume, socket limits, pairing and token expiry and input cleanup failures. Mock adapters prevent power operations. A real Windows indicator process started and closed successfully; its visual placement was not independently inspected. JavaScript syntax check passed. No iPhone, PWA installation, LAN, cellular, cursor, real screen capture, clipboard, or performance tests were performed. No Tailscale executable found on PATH or in `C:\Program Files\Tailscale\tailscale.exe`; other installation locations were not inspected.

Tray menu now has Pause remote input and Resume remote input. Pause disconnects the active WebSocket, releases held inputs and blocks reconnection while preserving device authorizations. It resets on server restart and does not disable authenticated HTTP file transfers. The tray interaction itself has not yet been physically tested.

Input cleanup now fails closed: an input error stops the session, and if disconnect cleanup fails, later controller sessions are rejected until a cleanup retry succeeds. This behavior has mocked coverage; actual Windows failure behavior has not been physically verified. Latest suite: 23 passed, one existing Starlette warning. JavaScript syntax validation passed.

Status requests now share a four-second metrics cache and serialize sampling, limiting duplicate GPU subprocesses during overlapping requests. The existing five-second dashboard polling remains unchanged. Latest suite: 25 passed, one existing Starlette warning. This is a tested reduction in duplicate work, not a measured CPU or latency benchmark.

File transfers now reject an existing linked/reparse-point transfer directory and reparse-point file entries. A test created a real Windows junction in a temporary directory and verified that list, download and upload were rejected. Latest suite: 26 passed, one existing Starlette warning. Checks are path-based and do not eliminate filesystem replacement races; keep file transfer disabled pending further review.

Keyboard UI now includes F1–F12, navigation keys, and selectable Ctrl/Alt/Shift/Windows modifiers for a single key. Modifier choices clear after sending and on disconnect; the server caps chords at four keys. Latest suite: 27 passed, one existing Starlette warning; JavaScript syntax passes. Keyboard UI interactions and Windows/iPhone behavior have not been physically verified.

In-process tests now cover simulated private HTTPS proxy Host and Origin handling for pairing, status and WebSockets, including rejected mismatches. Latest suite: 29 passed, one existing Starlette warning. No actual TLS, proxy, Tailscale or phone was tested.

HTTPS origins supplied to the launcher are now validated and canonicalized before use, including lowercasing hostnames and removing default port 443. Parameterized tests cover malformed input and a normalized pairing/WebSocket flow. Latest suite: 54 passed, one existing Starlette warning. This does not validate real HTTPS or iPhone connectivity.

Uploads now recheck authorization during receipt and before committing, and monitoring rechecks after sampling. Tests revoke a device during each operation and verify denial and partial-file cleanup. File transfer remains disabled pending further security work.

Uploads now have a 250 MiB aggregate folder quota and a single concurrent upload slot, in addition to the 25 MiB per-file limit. Tests cover quota boundaries, partial-file cleanup and slot release. Latest suite: 58 passed, one existing Starlette warning. The quota uses a directory snapshot; local filesystem changes and stalled uploads still need consideration.

Uploads now time out after 15 seconds without a chunk or 120 seconds total; partial files are removed and the slot released. Tests cover idle and total deadlines. Latest suite: 60 passed, one existing Starlette warning. These limits and behavior on slow mobile links remain unverified.

Downloads now recheck authorization as ASGI chunks are sent and abort when access is lost; byte-range behavior and revocation are tested in process, but real network and browser behavior remain unverified. Socket teardown now shields input and preview cleanup from cancellation after an intermittent preview test failure. Latest suite: 63 passed, one existing Starlette warning; the affected preview test also passed five consecutive targeted runs.

Touchpad cancellation now ends the entire gesture, discards pending movement, and releases held inputs when either pointer is cancelled or capture is lost. A first tap immediately after page load no longer starts a drag. Three simulated JavaScript gesture tests passed; the Python suite remains 63 passed with one existing warning. Physical touch and iPhone behavior remain unverified.

Known issues: preview indicator visibility and screen behavior require physical Windows testing; WebSocket limits need further stress testing; file quota races, filesystem races/reparse-point handling and mobile upload timeout behavior require review. Keyboard IME/live input and gyroscope are experimental; touchpad is height-capped; metric wrapping and GPU temperature label were improved but not visually verified. See SECURITY.md and ROADMAP.md.

Next: continue authentication/session hardening and review remaining security blockers. Verify preview, UI and physical input on Windows and iPhone when devices are available. Private iPhone exposure is not yet approved.
