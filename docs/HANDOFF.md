# Handoff

## Resume here: iPhone reconnect loop

The user is ending this chat and wants the next session to investigate a new connection failure before continuing feature work. After restarting DeskPilot to test the recent iPhone Backspace/text changes, the user reported that the iPhone kept connecting and disconnecting. Their server output showed repeated accepted/open WebSocket connections after startup. It did **not** show the application `ready` message, close codes, a traceback, or the cause. The logs alone do not prove that the iPhone was authenticated, which client owned the active session, or why it closed. Do not claim a diagnosis or claim the new keyboard fix was physically verified.

Previously, the user reported a successful iPhone connection and mouse movement over a private HTTPS Tailscale Serve proxy. They then reported that iPhone Backspace could not correct text already sent. The latest uncommitted changes added `deskpilot/web/text_input.js`, native-delete best-effort handling, explicit PC-key buttons, and server text acknowledgements; these passed simulations but have not yet been successfully tested on the iPhone. The new reconnect symptom appeared during the requested restart/retest. Do not assume the text changes caused it without evidence.

Read-only checks at handoff found a DeskPilot process listening on `127.0.0.1:8765`, Tailscale running with the PC online, and one foreground Serve proxy to that loopback port. The user had been told to keep the foreground Serve window open. The user's pasted log contained a pairing code; do not copy it into documents, logs, tests or reports. Treat it as exposed and have the user generate a fresh code if pairing is needed.

First inspect Git status and preserve **all** existing uncommitted/untracked work. At handoff the branch was `main` and the working tree contained the ongoing application, documentation and test changes, including untracked `deskpilot/web/text_input.js` and tests. Do not reset, clean, commit, push or modify the environment/network configuration without the required authorization. The current running process may not load later source edits until restarted; preserve the Tailscale origin and foreground Serve setup.

Investigate with the smallest safe, reproducible steps: confirm only the intended iPhone controller is active and close any extra PC browser tab or other PWA instance; inspect the current frontend and server session lifecycle, static assets and `text_input.js` loading; identify the actual WebSocket close reason and whether `ready` is received. Existing server paths use 1008 for several policy/auth cases, 1013 for pause/busy/connection limits and 1011 for input-cleanup failure; a browser may instead report 1006 for a failed handshake or transport loss. These are investigation clues, not a diagnosis. Use sanitized diagnostics only: never record tokens, pairing codes, typed/clipboard text, screenshots, full device addresses or user-specific URLs. Do not weaken Origin checks, authentication, TLS validation or loopback binding to troubleshoot. Test fixes with fake input and an actual loopback WebSocket as appropriate, then ask the user to verify on the physical iPhone.

Last completed checks **before** the reconnect report: 93 Python tests passed with one existing Starlette/httpx warning, and 35 simulated frontend tests passed. No tests were rerun in this handoff-only turn. The product is not production-ready or approved for sharing; screen/file security, physical-device behavior, release packaging and independent review remain open.

## Update: reconnect diagnostics added

Reconnect-loop diagnostics (no confirmed cause): WebSocket closes now carry a sanitized reason (`busy`, `paused`, `auth`, `origin`, `revoked`, `connection_limit`, `rate_limited`, `too_large`, `cleanup_failed`) and the client shows a matching hint, including a clear message when another controller (e.g. a PC browser tab) holds the session, which is the most plausible silent cause of repeated connect/disconnect but is unproven. Client retry now uses capped exponential backoff (2s to 16s plus jitter), reset on `ready`. Tests: 94 Python (one added for the second-controller `busy` rejection) and 35 simulated frontend pass, one existing warning. Restart DeskPilot and refresh the iPhone page, then report the on-screen hint; physical verification is outstanding.

## Update: unattended bug-hunt

Bug-hunt pass (code review of server, adapter and launcher; no physical testing): an unexpected non-OSError exception from the input adapter now sends a generic error, stops the session and releases input instead of dropping the socket with a traceback and a reconnect loop. A corrupt `devices.json` now fails closed (no devices paired) and is kept as `devices.corrupt.json` instead of crashing startup. Tray mode no longer prints the pairing code to the console; use the tray's New pairing code (headless still prints it). Tests: 96 Python pass, 35 simulated frontend pass, one existing warning. Known unfixed: adapter text typing blocks the event loop while typing (up to 4000 characters), file path checks remain race-prone (only a same-user local process can exploit this, but file transfer stays disabled by default), no LICENSE chosen, no installer, no independent review. Production/sharing is NOT approved: it needs physical iPhone/Windows verification and independent review, which cannot be done unattended.

## Update: UI/UX polish

UI/UX polish pass: redesigned stylesheet (tokens, light/dark, safe-area padding, 44px targets, focus rings, reduced motion, landscape layout); status pill with colour state; pairing screen with labels, digit-only input, Enter-to-submit, inline pairing errors; bottom tab bar with icons and aria-current; auto-dismissing tap-to-close toast; touchpad height sized so Drag lock/Air mouse stay on screen; Keys panel grouped into collapsible sections; Preferences collapsed; Forget this device now asks for confirmation and is styled as destructive; PWA meta tags and manifest fields added. Verified: rendered at 390x844 and 844x390 in headless Brave (Chromium, desktop engine) against a fake-adapter server, and 35 simulated frontend plus 96 Python tests pass. NOT verified: real iOS Safari rendering, installed-PWA safe areas, touch feel, VoiceOver/accessibility audit, dark-mode screenshots, and the icons are unchanged placeholders. This is polish, not a production sign-off.

## Update: connection working

User reported (2026-12-04) that, after the diagnostics, UI redesign and restart, the iPhone connects and the status pill shows green Connected. The earlier reconnect loop was not reproduced or root-caused by us; it is unconfirmed whether a second controller or a stale session caused it. Keyboard/Backspace, gestures, revocation and installed-PWA behaviour on the iPhone are still not reported as verified. Product goal stated by the user: a better alternative to Remote Mouse.

## Earlier context

Read STATUS.md, SECURITY.md and REQUIREMENTS.md first. M0 was an audit, not an end-to-end approval. The existing app runs on loopback; a private Serve topology is proposed but has not been configured or verified. Do not expose it until the identified security blockers are resolved. Unpair and tray revoke-all signal the active session. Preview requires local config, a per-device grant, active matching session, explicit start and a persistent topmost PC indicator; capture is serialized with stop and discarded on revocation. WebSockets validate Host and cap concurrent sockets and initial authentication size. Tokens expire after 30 days; client re-pair behavior is not physically verified. Input cleanup attempts all buttons/keys and retains failed releases for retry. The latest full suite passed 90 Python and 17 simulated frontend tests with one upstream warning. A real indicator start/stop smoke test passed, but visual placement and actual capture remain unverified. Physical Windows release behavior remains unverified. No dependencies were installed. A Git repository exists; inspect status and preserve changes. No real power or physical phone tests were run. Next: session security and the remaining M1 blockers.

User confirmed local start and pairing and successfully tested the five-second delayed send control typing into Notepad. It cancels on socket disconnect, including page hiding. Other input paths and iPhone use remain unverified.

Tray Pause/Resume remote input was added with mocked integration tests (22 tests pass). Pause disconnects WebSockets and blocks reconnection until resume; it preserves pairing, resets on restart, and does not block authenticated HTTP file transfers. Physical tray testing is pending.

Input command release failures now stop the session. Failed disconnect cleanup blocks subsequent controller admission until retry succeeds; frontend reports this state. Mocked tests pass (23 tests); physical Windows failure and recovery remain unverified. A Git repository now exists on branch main with an origin; inspect its status before changes and do not push or commit without authorization.

Status metrics share a four-second in-memory sample, with a lock preventing overlapping sampling. Tests cover cache expiry and concurrent requests; the latest full suite passed 25 tests with one upstream warning. No performance benchmark has been run.

File-transfer paths now reject reparse-point directories and entries; a Windows junction test passes. The checks remain vulnerable to filesystem changes between checking and opening, so do not mark the file capability safe or enable it by default. Latest suite: 26 passed, one upstream warning.

Keyboard UI now exposes F1–F12, navigation keys and one-shot modifier selection (up to three modifiers plus one key). Backend chord-size coverage and syntax check pass; latest suite 27 passed, one upstream warning. Frontend interaction and physical key behavior are unverified.

The latest suite is 29 passed with one existing warning. Tests now simulate private HTTPS proxy Host and Origin headers for pairing, status and WebSockets; no actual proxy, TLS or iPhone was tested.

Launcher HTTPS origins are validated and canonicalized by `canonical_https_origin` before building the allowlist and QR URL. Latest suite: 54 passed with one existing warning; real TLS, proxy and phone validation remain outstanding.

Authorization is rechecked during uploads and after hardware sampling; tests cover revocation while each is in progress. Path races remain open.

Upload limits now include a 250 MiB snapshot-based folder quota and one active upload. Local filesystem races remain open. The quota does not remove existing files.

Uploads now have 15-second idle and 120-second total timeouts; tests cover stalled and slow uploads, cleanup and slot reuse. Timeouts are not yet validated on mobile networks; file-path races remain open.

Downloads now recheck authorization at each ASGI output chunk and abort if it is lost; already sent/buffered bytes cannot be recalled. Unit and in-process integration tests cover revocation and byte ranges, not real network/browser interruption. Socket teardown now shields preview/input cleanup from cancellation; the affected test passed five repeated runs. Latest suite: 63 passed, one warning. AnyIO was already installed transitively and is now explicitly declared because the application uses its cancellation shield; no packages were installed.

Touchpad cancellation now ends the whole gesture and clears pending movement, and an early first tap no longer initiates drag. Run `node --test tests/frontend/gesture.test.cjs` for simulated pointer tests; Node is optional for development and not an application dependency. Physical iPhone gesture tests are outstanding.

Pending cursor movement is now sent before a tap or explicit mouse-button click; if sending movement fails, the click is withheld with feedback. Six Node gesture tests and 63 Python tests pass; no physical cursor or latency measurements have been made.

Drag lock and double-tap drag also flush pending movement before starting a hold. A failed movement blocks drag start, while drag release is still attempted. Ten simulated Node gesture tests and 63 Python tests pass; physical drag behavior remains unverified.

Touchpad settings now include a device-local Natural scrolling preference, on by default to preserve the previous direction. The preference reverses both axes when off and clears queued scroll on change. Eleven simulated Node gesture tests and 63 Python tests pass; physical scrolling and Safari persistence are unverified.

Tray revocation now reports success, failure or an unavailable server instead of failing silently; physical notifications are unverified. Latest suite: 66 Python tests and 11 simulated gesture tests passed, with one upstream warning. ROADMAP.md now lists concrete private-test and public-release criteria. Production and sharing are not ready; no release date is established.

Latest suite: 79 Python tests and 17 simulated frontend tests pass, with one upstream warning. A real ephemeral loopback Uvicorn/WebSocket test verifies pairing, mock input cleanup and revocation; it is not an iPhone or TLS test. Sensitive capability values must be JSON booleans. Dashboard now shows matched-ping WebSocket RTT and disables unavailable power controls; physical verification remains outstanding. Tailscale service/executable was not found by read-only PATH, service-name and default-path checks; other locations were not exhausted. No network configuration or installation was changed.

The tray now has **Refresh device list** and **Revoke a device** actions. Device names are sanitized, token hashes are not displayed, and selected-device revocation uses the existing cleanup path. Tests cover selection, isolation and active-session release; actual Windows menu/notifications remain unverified. Latest suite: 82 Python and 17 simulated frontend tests pass, with one warning.

Sensitive features now need both the global PC configuration switch and an explicit per-device grant; legacy/new devices default to no grants. The tray has **Device permissions** with explicit Grant/Remove grant actions; refresh the device list after changes. Headless mode has no grant UI. Tests cover isolation, legacy migration, save failure, mid-operation removal and power nonce invalidation. Latest suite: 90 Python and 17 simulated frontend tests pass, one warning. Real tray, iPhone and network tests are still required; file transfer remains unsuitable until path races are addressed.

The user reported completing the guided Windows check of the device-permission display and pause/resume reconnection. Granting, revocation and held-input release were not physically tested. Read-only inspection found the four sensitive runtime switches false, and no Tailscale service/PATH/default executable. The user wants guidance toward iPhone testing; installation, VPN and private Serve setup must be intentional and are not yet completed. Production/sharing remains unapproved.

Update: user reported Tailscale connected on PC and iPhone. PC read-only checks now show Tailscale 1.106.4 running, one online peer, no reported Serve web/TCP mappings, and DeskPilot listening on loopback. The online peer has not been independently identified. Private Serve/HTTPS and physical iPhone operation are still untested; earlier Tailscale absence was before installation.

The user subsequently started a foreground Serve proxy; a read-only check found one proxy to loopback port 8765 and no enabled Funnel entries. The Serve window must stay open. DeskPilot was then restarted with the exact HTTPS origin for the basic iPhone test below.

Update: the user reports successfully connecting from iPhone and moving/controlling the mouse through the private connection. Do not infer that individual gestures, keyboard/Unicode, revocation, reconnection, cellular or PWA installation were verified. Next guide the user through safe Notepad input and touch tests, followed by session interruption/revocation. Foreground Serve must remain open. This is not a release approval.

User reported that iPhone Backspace could not correct text already sent. `text_input.js` now handles reported empty-draft Backspace/Delete events with duplicate-event suppression and supplies explicit PC Backspace/Delete/Enter controls. Text commands carry request IDs and are retained until adapter acknowledgement; uncertainty requires user review before retry. Live typing buffers while awaiting acknowledgement and pauses on detected ambiguous edits, but iOS autocorrect/dictation events cannot be assumed complete or uniform. Tests: 93 Python, 35 simulated frontend, one existing warning. The running companion must be restarted with its existing HTTPS origin and the iPhone page refreshed before testing; keep foreground Serve open. Physical iPhone validation is outstanding.
