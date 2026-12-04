# Testing

Automated suite: `.\.venv\Scripts\python.exe -m pytest -v`; Fake adapter captures operations and never calls real Windows power. Current tests cover basic authentication/origin, WebSocket validation, active unpair and revoke-all cleanup, other-device isolation, reconnection, attempt limits, static assets, mocked power nonce, simple file behavior, preview authorization, indicator failure and in-flight revocation. See STATUS.md for observed results. Coverage does not establish safety against concurrent connections, cleanup races, reparse points, rate/size exhaustion, expired codes, fuzz inputs, or browser compromise.

Next layers: unit tests for validators and clock boundaries; integration/security tests for revocation, release, resource limits and file races; frontend tests for pointer cancellation, live input/composition and reconnect; physical Windows tests in a safe editable document; physical iPhone Safari and installed PWA tests over approved HTTPS; performance and long-running tests with actual measurement. Never use real power actions in automated tests; do not claim unrun tests.

An integration test simulates repeated input-release failure, checks that the session stops and reconnection is denied, and verifies reconnection after cleanup succeeds. This does not simulate an actual OS input failure or process crash.

The file-transfer test creates a Windows directory junction in pytest's temporary directory and checks that list, download and upload reject it. It does not establish safety against concurrent filesystem replacement or every Windows reparse-point type.

Private HTTPS proxy tests supply simulated Host and Origin headers directly to TestClient, including both external and loopback Host values. They are not a TLS handshake, proxy integration or iPhone test.

Origin validation tests cover hostname case, default and non-default ports, IP literals, malformed ports, credentials, paths and other invalid forms, plus in-process pairing and WebSocket use of a canonicalized origin.

In-process asynchronous tests revoke a device during a streaming upload and during metrics collection; they check for a 401 and removal of partial uploads. They do not prove race-safe filesystem access.

Upload tests use a reduced test-only quota to exercise the exact limit, rejected partial-file cleanup and the single-upload slot. They do not test concurrent local filesystem modifications.

In-process tests use shortened deadlines to verify idle and total upload timeouts, partial-file removal and reuse of the slot. These tests do not establish suitable timeout values for a real mobile connection.

Download tests verify authorization loss before headers and during an ASGI stream, prevent server pathsend bypass, and check a byte-range response. They do not measure already-buffered network bytes or verify browser handling of an interrupted download.

If Node.js is already available, run `node --test tests/frontend/gesture.test.cjs` for simulated pointer cancellation, lost capture during drag and an early first tap. These tests are separate from pytest and do not require Node to run the application. They do not replace physical touch testing.
