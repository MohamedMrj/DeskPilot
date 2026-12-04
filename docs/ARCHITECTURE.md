# Architecture

`__main__.py` starts Uvicorn on 127.0.0.1:8765 and the pystray companion. `server.py` owns pairing, token hashes, exact origins, HTTP capabilities and a single authenticated WebSocket; `core.py` adapts Windows input, monitoring, screenshots, clipboard and configured app launches. `web/` serves static PWA assets. Runtime config and device hashes live under `%LOCALAPPDATA%\DeskPilot`; the browser stores a bearer token in localStorage. Status is polled and movement is batched client-side. Screenshot preview is repeated JPEG HTTP requests, not video; `preview_indicator.py` supplies a topmost Windows indicator while an explicitly started, authorized preview is active. Sensitive capabilities default to false for a newly created config; existing config was not inspected or changed.

The protocol is not yet transport-independent or independently security-reviewed. See SECURITY.md for trust boundaries and CONNECTIVITY.md for the proposed proxy topology.

Monitoring samples are cached in memory for four seconds and concurrent status requests share one sample; the frontend requests status roughly every five seconds while the PC tab is active. No background GPU sampling is scheduled when there are no requests.

Sensitive operations require both a local `config.json` capability switch and a per-device grant in `devices.json`. Grants default to false, including for legacy records, and are managed through the local tray. The device identifier is a token hash and is not shown in the menu. Headless mode currently has no grant-management interface.
