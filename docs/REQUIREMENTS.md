# Requirements traceability

Status key: V = implemented and verified for the stated evidence only; U = implemented but device behavior unverified; P = partial; N = not implemented; T = technically constrained; B = blocked. Source inspection is evidence of implementation, not device verification. Baseline user-reported observations and automated tests are recorded in STATUS.md. Each row groups closely related requirements; missing elements remain open.

| ID | Requirement | Status | Evidence / gap |
|---|---|---|---|
| GEN-01 | Local-first Windows Python companion and iPhone PWA, no mandatory subscription/ads | P | `__main__.py`, `web/`; private phone path currently needs external VPN, no distribution validation |
| GEN-02 | Fast, lightweight, secure, maintainable and accessible public product | B | No measurements, full review or release validation |
| MOU-01 | Relative trackpad, speed, acceleration, precision, modes | P | user reports moving the mouse from iPhone; sensitivity/modes and virtual layout are not validated |
| MOU-02 | Tap/double tap/drag lock/two-finger horizontal and vertical scroll, natural scroll and configurable gestures | P | `app.js` gesture code and saved natural-scroll preference; broader gesture configuration and physical validation outstanding |
| MOU-03 | Configurable left/right/middle/back/forward, layout and mapping | P | Button ordering and x1/x2 exist; not arbitrary mapping or left-handed preset |
| MOU-04 | Coalescing, backpressure, priority, smoothing, 60Hz, jitter/DPI/multi-monitor | P | Animation-frame batching and bufferedAmount limits; no benchmarks or complete priority/DPI design |
| MOU-05 | Safe held-button/key release on disconnect, focus loss and end | P | disconnect/revocation cleanup and multi-pointer cancellation covered by mocks; physical input and OS failure tests outstanding |
| MOU-06 | Optional gyro with calibration, permission and fallback | P | experimental motion code; calibration, drift and physical iOS tests outstanding |
| KEY-01 | Native keyboard, send text, live input, dictation and Unicode English/Swedish/Arabic | P | acknowledgements, draft preservation, best-effort native deletion and explicit PC keys added; iPhone IME, autocorrection, dictation and Unicode unverified |
| KEY-02 | Full modifiers, sticky state, F1–F12, navigation keys, shortcuts and favorites | P | one-shot modifier selection, function/navigation keys and basic shortcuts exposed; favorites and physical verification outstanding |
| KEY-03 | Explicit bidirectional clipboard | U | capability-gated manual commands; Windows/iPhone behavior unverified |
| MED-01 | Play/pause, skip, seek, mute and volume adjustment | U | media/shortcut commands implemented; actual application behavior unverified |
| MED-02 | Actual volume synchronization/slider and genuine media metadata | N | no Windows volume or media-session integration |
| MED-03 | Movie/music/browser/custom profiles and browser shortcuts | P | basic preset selection and shortcut buttons; no custom profiles |
| PRE-01 | Presentation start/next/previous/end/black screen/timer/configuration | P | basic key shortcuts only; no timer, black screen or editor |
| APP-01 | Approved installed app launch, discover/configure, favorites/icons/order/profiles | P | config allowlist of existing absolute executables; no discovery or editing UI |
| POW-01 | Lock/sleep/restart/shutdown, confirmation and local capability | P | nonce + browser confirm, local config; mock tests pass, actual behavior unverified |
| SCR-01 | Explicitly enabled authorized screenshot preview, local indicator, stop/session lifecycle and no persistence | P | session-bound JPEG endpoint and indicator implemented; mocked lifecycle tests pass, actual visual/capture/iPhone validation outstanding |
| SCR-02 | Real streaming, monitors, adaptive quality/FPS and bandwidth | N | periodic JPEG only; no video streaming |
| FIL-01 | Secure bidirectional selected/shared files, progress, cancellation, history and configured destination | P | restricted directory, size/quota limits and one upload slot; no progress/cancellation/history/configurable folder; filesystem races remain |
| MON-01 | CPU/GPU/RAM/storage, available storage, VRAM, labelled temperatures and network | P | CPU/RAM/storage and optional NVIDIA GPU/temp in `core.py`; UI labels GPU temperature; other metrics and physical verification outstanding |
| MON-02 | Utilization history, latency and low-overhead generic hardware support | P | PC tab polls every 5s; GPU samples shared in a 4s cache and WebSocket RTT is displayed; no historical charts, physical latency or overhead benchmark |
| MAC-01 | Bounded editable macros, mouse/keys/delays, favorites, cancel/import/export | P | browser-local shortcut sequences limited to ten chords; no validated server macro schema or full editor |
| PER-01 | Themes, sensitivities, navigation/buttons, profiles, preferences/reset and nonsecret import/export | P | browser localStorage themes and some ordering/settings; no complete layout editor, reset or safe export |
| UI-01 | Premium responsive iPhone UX, four tabs, settings, safe areas, accessible contrast/reduced motion | P | basic four tabs and safe-area CSS; M2 redesign and accessibility validation outstanding |
| UI-02 | Actual status, reconnection, understandable errors, disabled unavailable actions, command feedback | P | connection status/retry and some capability disabling exist; no comprehensive feedback or retry state |
| NET-01 | Direct secure local HTTPS without mandatory internet, QR/manual/saved computers/discovery | B | loopback only; trusted certificate/listener and discovery design not implemented |
| NET-02 | Private remote HTTPS, cellular, reconnection and access control | P | user reports iPhone connection and mouse movement via private Serve; cellular, reconnection and policy/security validation outstanding |
| NET-03 | Browser PWA discovery, Bluetooth HID and haptics | T | browser platform limitations; native alternative not evaluated; see CONNECTIVITY.md |
| SEC-01 | One-time expiring codes, limits, random tokens, origin checks, revocation | P | automated tests cover code expiry and active-session revocation; physical Windows cleanup not tested |
| SEC-02 | Expiring sessions, per-device capabilities and secure credential storage | P | 30-day tokens and local per-device grants for four sensitive features; browser localStorage and PC ACL review/physical validation outstanding |
| SEC-03 | Input/message/rate/connection limits and emergency disconnect | P | validation, rate/frame/connection caps and input pause exist; pause does not block HTTP transfers, physical and stress tests outstanding |
| SEC-04 | Sensitive capabilities locally disabled by default; no shell, restricted files/apps | P | defaults and allowlist exist; screen/file blockers and actual current config unknown |
| PERF-01 | Idle CPU/memory, active CPU, RTT, throughput, queue, reconnect, preview bandwidth, monitoring overhead | N | no benchmark results; targets are aspirational |
| WIN-01 | Tray start/stop, status, pairing/QR, device list/revoke, settings/capabilities/diagnostics/emergency | P | user confirmed permission display and pause/resume; actual grant/revoke and held-input release unverified; pause does not block HTTP files |
| WIN-02 | Optional transparent reversible startup | U | `startup.ps1` exists; actual install/removal not tested or enabled by audit |
| QA-01 | Unit/integration/security/frontend/Windows/iPhone tests, no real power actions | P | 93 Python and 35 simulated frontend tests pass, including real loopback transport with fake input; broader and physical coverage outstanding |
| REL-01 | Installer/uninstaller, onboarding, versions, notes and integrity-verified optional updates | N | source starter only; packaging not investigated in M0 |
| DOC-01 | Durable project instructions, status, requirements, architecture, decisions and handoff | V | files created during M0; must be maintained as work proceeds |
| GIT-01 | Preserve existing changes, ignore secrets, private remote only with permission | P | Git repository and origin now exist; working state inspected; no remote or commit changes made by agent |
