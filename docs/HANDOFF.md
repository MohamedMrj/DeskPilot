# Handoff

Read STATUS.md, SECURITY.md and REQUIREMENTS.md first. M0 was an audit, not an end-to-end approval. The existing app runs on loopback; a private Serve topology is proposed but has not been configured or verified. Do not expose it until the identified security blockers are resolved. Unpair and tray revoke-all signal the active session. Preview requires local config, active matching session, explicit start and a persistent topmost PC indicator; capture is serialized with stop and discarded on revocation. WebSockets validate Host and cap concurrent sockets and initial authentication size. Tokens expire after 30 days; client re-pair behavior is not physically verified. Input cleanup attempts all buttons/keys and retains failed releases for retry. The latest full suite passed 60 tests with one upstream warning. A real indicator start/stop smoke test passed, but visual placement and actual capture remain unverified. Physical Windows release behavior remains unverified. No dependencies were installed. A Git repository exists; inspect status and preserve changes. No real power or physical phone tests were run. Next: session security and the remaining M1 blockers.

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

Touchpad cancellation now ends the whole gesture and clears pending movement, and an early first tap no longer initiates drag. Run `node --test tests/frontend/gesture.test.cjs` for three simulated pointer tests; Node is optional for development and not an application dependency. Physical iPhone gesture tests are outstanding.
