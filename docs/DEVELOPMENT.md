# Development

Use `.\.venv\Scripts\python.exe -m pytest -v`. Existing .venv is preserved. `setup.ps1` uses the centralized Python 3.12 SDK only if .venv is absent; override with `-Python 'C:\path\to\python.exe'`. `-Dev` additionally installs requirements-dev.txt into .venv. Setup installs packages and needs network access; it was not run during the audit. An incomplete .venv is deliberately not overwritten. `start.ps1` uses the venv and passes an optional exact HTTPS origin. No global PATH, startup, firewall or network changes are made by these scripts during audit.

Installed versions checked: FastAPI 0.165.1, Starlette 1.10.0, Uvicorn 0.55.0, Pydantic 2.14.4, psutil 7.2.2, pynput 1.8.2, pystray 0.19.5, Pillow 13.0.0, pyperclip 1.11.0, qrcode 8.2, websockets 17.4, pytest 9.2.0, httpx 0.29.0. Production requirements are ranges, not a lockfile.

Starlette's [TestClient documentation](https://starlette.dev/testclient/) says httpx remains supported but deprecated in favor of httpx2. The warning is from importing FastAPI's TestClient. Keep current working environment, do not suppress it; evaluate httpx2 compatibility and an isolated dev-dependency migration with tests separately. No dependency upgrade was made.

AnyIO is listed directly in production requirements because the server uses its cancellation shield; the installed environment already contained AnyIO 4.16.0 and no installation was performed for this change.

iOS editing events do not cover every text modification consistently. [MDN's beforeinput documentation](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event) describes missing or non-cancelable events, and a [WebKit issue](https://bugs.webkit.org/show_bug.cgi?id=261764) reports iOS dictation without composition events. Therefore native empty-field deletion is best effort, explicit PC-key buttons are available, and live typing remains experimental. Do not claim physical compatibility from simulations alone.
