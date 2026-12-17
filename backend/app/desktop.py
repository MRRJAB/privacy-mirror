"""Entry point of the Windows package: no terminal, one instance, the browser opens by itself, and a clean stop.

    pythonw -m app.desktop

Models, policies and counters live in %LOCALAPPDATA%\\PrivacyMirror, so a new version of the folder keeps them. The
application stops with the Quit button, or after one hour without any open page.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

PORTS = range(8765, 8775)
IDLE_SECONDS = 3600
APP = "Privacy Mirror"


def data_folder() -> Path:
    base = os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share"
    return Path(os.environ.get("PM_DATA_DIR") or Path(base) / "PrivacyMirror")


def tell(text: str) -> None:
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, text, APP, 0x10)  # error icon
    else:
        print(text, file=sys.stderr)


def running_instance() -> int | None:
    """Port of a packaged Privacy Mirror that already answers on this computer."""
    for port in PORTS:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                pass
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=2) as r:
                if json.load(r).get("packaged") is True:
                    return port
        except (OSError, ValueError):  # nothing there, or another program
            continue
    return None


def first_instance() -> bool:
    """A named mutex, released by Windows when the process ends: two quick clicks never start two servers."""
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW(None, False, "Local\\PrivacyMirrorDesktop")
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def free_port() -> socket.socket:
    for port in PORTS:
        sock = socket.socket()
        try:
            if sys.platform == "win32":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(("127.0.0.1", port))
            return sock
        except OSError:
            sock.close()
    raise OSError(f"Ports {PORTS[0]} to {PORTS[-1]} are all in use.")


def copy_models(bundled: Path, models: Path) -> None:
    """The models of the package, subfolders included (ocr-arabic). A model that is already there is kept."""
    for file in bundled.rglob("*.onnx"):
        target = models / file.relative_to(bundled)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)


def prepare(data: Path, port: int) -> None:
    """The environment must be complete before the application modules are imported."""
    models = data / "models"
    models.mkdir(parents=True, exist_ok=True)
    copy_models(Path(__file__).resolve().parents[1] / "models", models)
    os.environ |= {"PM_PACKAGED": "1", "PM_HOST": "127.0.0.1", "PM_PORT": str(port), "PM_DATA_DIR": str(data),
                   "PM_MODELS_DIR": str(models)}


def serve(sock: socket.socket, open_browser: bool) -> None:
    import uvicorn

    from app.main import app

    last = time.monotonic()
    active = 0

    async def watched(scope, receive, send) -> None:
        nonlocal last, active
        active += 1
        try:
            await app(scope, receive, send)
        finally:
            active -= 1
            last = time.monotonic()

    # The lifespan scope stays open as long as the server: it counts for one.
    server = uvicorn.Server(uvicorn.Config(watched, log_level="warning", access_log=False, timeout_graceful_shutdown=5))

    def stop() -> None:
        server.should_exit = True

    app.state.stop = stop

    def watch() -> None:
        while not server.started and not server.should_exit:
            time.sleep(0.1)
        if open_browser and server.started:
            webbrowser.open(f"http://127.0.0.1:{sock.getsockname()[1]}/")
        while not server.should_exit:
            time.sleep(5)
            if active <= 1 and time.monotonic() - last > IDLE_SECONDS:
                stop()

    threading.Thread(target=watch, name="watch", daemon=True).start()
    server.run(sockets=[sock])


def main() -> int:
    open_browser = "--no-browser" not in sys.argv
    data = data_folder()
    try:
        if not first_instance():
            for _ in range(60):  # the first one may still be starting
                port = running_instance()
                if port:
                    if open_browser:
                        webbrowser.open(f"http://127.0.0.1:{port}/")
                    return 0
                time.sleep(0.5)
            tell("Privacy Mirror is already starting or stopping. Wait a few seconds, then try again.")
            return 1
        data.mkdir(parents=True, exist_ok=True)
        if sys.stdout is None or sys.stderr is None:  # pythonw has no console
            sys.stdout = sys.stderr = (data / "privacy-mirror.log").open("w", encoding="utf-8", buffering=1)
        sock = free_port()
        prepare(data, sock.getsockname()[1])
        serve(sock, open_browser)
    except Exception as exc:  # nobody reads a traceback without a console
        tell(f"Privacy Mirror could not start.\n\n{type(exc).__name__}: {exc}\n\nDetails: {data / 'privacy-mirror.log'}")
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
