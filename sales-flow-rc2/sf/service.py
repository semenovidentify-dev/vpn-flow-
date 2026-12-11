"""Background service via launchd (per-user LaunchAgent). One mechanism for
'runs when the window is closed', restart-on-crash and optional start at login."""
from __future__ import annotations

import os
import plistlib
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from .config import WEB_PORT, Secrets, home_dir

LABEL = "app.salesflow.serverlab.daemon"


def _uid() -> int:
    return os.getuid()


def _program_args() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "run"]
    return [sys.executable, "-m", "sf", "run"]


def _plist_path() -> Path:
    d = home_dir() / "launchd"
    d.mkdir(exist_ok=True)
    return d / f"{LABEL}.plist"


def _login_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def _plist_bytes() -> bytes:
    log = str(home_dir() / "logs" / "launchd.log")
    (home_dir() / "logs").mkdir(exist_ok=True)
    return plistlib.dumps({
        "Label": LABEL, "ProgramArguments": _program_args(), "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False},
        "ProcessType": "Background", "ThrottleInterval": 10,
        "StandardOutPath": log, "StandardErrorPath": log,
        "EnvironmentVariables": {"PYTHONUNBUFFERED": "1"}})


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def is_loaded() -> bool:
    return _launchctl("print", f"gui/{_uid()}/{LABEL}").returncode == 0


def ensure_running() -> None:
    path, data = _plist_path(), _plist_bytes()
    changed = not path.exists() or path.read_bytes() != data
    if changed:
        path.write_bytes(data)
    if is_loaded() and changed:
        _launchctl("bootout", f"gui/{_uid()}/{LABEL}")
    if not is_loaded():
        r = _launchctl("bootstrap", f"gui/{_uid()}", str(path))
        if r.returncode != 0 and not is_loaded():
            raise RuntimeError(f"launchctl bootstrap failed: {r.stderr.strip()}")
    elif not _port_open():
        # loaded but not running (it was stopped from the UI): start it again
        _launchctl("kickstart", f"gui/{_uid()}/{LABEL}")


def set_autostart(on: bool) -> None:
    p = _login_plist_path()
    if on:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_plist_bytes())
    elif p.exists():
        p.unlink()


def stop_service() -> None:
    """Fully stop the background service (until the app is opened again)."""
    _launchctl("bootout", f"gui/{_uid()}/{LABEL}")


def uninstall_keep_settings() -> None:
    stop_service()
    for p in (_plist_path(), _login_plist_path()):
        if p.exists():
            p.unlink()


def _port_open() -> bool:
    try:
        socket.create_connection(("127.0.0.1", WEB_PORT), timeout=0.5).close()
        return True
    except OSError:
        return False


def open_ui() -> None:
    ensure_running()
    for _ in range(60):
        if _port_open():
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Служба не ответила за 30 секунд. Лог: ~/Library/Application Support/SalesFlowServerLab/logs/")
    token = Secrets(home_dir()).web_token()
    url = f"http://127.0.0.1:{WEB_PORT}/?t={token}"
    if sys.platform == "darwin":
        subprocess.run(["/usr/bin/open", url], check=True)
    else:
        webbrowser.open(url)
