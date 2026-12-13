"""Log in through a real browser window.

Single sign-on and LMS launches only work in a browser. This opens a Chromium based browser with a
temporary profile, lets the user log in however they normally do, and watches the requests of
the CodeGrade page until one carries a session token.
"""

from __future__ import annotations

import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from urllib.parse import urlsplit

from websockets.exceptions import ConnectionClosed, WebSocketException
from websockets.sync.client import ClientConnection, connect

_LINUX = (
    "google-chrome-stable",
    "google-chrome",
    "chromium",
    "chromium-browser",
    "microsoft-edge-stable",
    "microsoft-edge",
    "brave",
    "brave-browser",
    "vivaldi-stable",
    "vivaldi",
)
_MACOS = ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser", "Vivaldi")
_WINDOWS = (
    r"Google\Chrome\Application\chrome.exe",
    r"Microsoft\Edge\Application\msedge.exe",
    r"BraveSoftware\Brave-Browser\Application\brave.exe",
    r"Vivaldi\Application\vivaldi.exe",
)
_START_TIMEOUT = 20


class BrowserError(Exception):
    """The browser could not be used to log in."""


def find_browser() -> str | None:
    """Find an installed Chromium based browser."""
    if sys.platform == "win32":
        roots = filter(
            None, map(os.environ.get, ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"))
        )
        paths = [Path(root) / path for root in roots for path in _WINDOWS]
    elif sys.platform == "darwin":
        roots = (Path("/Applications"), Path.home() / "Applications")
        paths = [root / f"{n}.app/Contents/MacOS/{n}" for root in roots for n in _MACOS]
    else:
        return next(filter(None, map(shutil.which, _LINUX)), None)
    return next((str(path) for path in paths if path.is_file()), None)


def session_token(url: str, headers: dict[str, str], hosts: set[str]) -> str | None:
    """Get the token from a request, if it is an authenticated request to one of the hosts."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in hosts:
        return None
    if not parts.path.startswith("/api/"):
        return None
    for name, value in headers.items():
        if name.lower() == "authorization" and value.startswith("Bearer "):
            return value.removeprefix("Bearer ").strip() or None
    return None


def _debugger_url(process: subprocess.Popen[bytes], profile: Path) -> str:
    """Wait for the browser to write down the address of its debugger."""
    deadline = time.monotonic() + _START_TIMEOUT
    while time.monotonic() < deadline:
        with suppress(OSError, ValueError):
            port, path = (profile / "DevToolsActivePort").read_text().split()
            return f"ws://127.0.0.1:{port}{path}"
        if process.poll() is not None:
            break
        time.sleep(0.1)
    raise BrowserError("the browser did not start")


@contextmanager
def _open_browser(executable: str, *flags: str) -> Iterator[ClientConnection]:
    with tempfile.TemporaryDirectory(
        prefix="codegrade-exporter-", ignore_cleanup_errors=True
    ) as profile:
        process = subprocess.Popen(
            [
                executable,
                f"--user-data-dir={profile}",
                "--remote-debugging-port=0",
                "--no-first-run",
                "--no-default-browser-check",
                *flags,
                "about:blank",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            address = _debugger_url(process, Path(profile))
            with connect(address, max_size=None, proxy=None) as socket:
                yield socket
                with suppress(ConnectionClosed):
                    socket.send(json.dumps({"id": 0, "method": "Browser.close"}))
                    process.wait(5)
        finally:
            if process.poll() is None:
                process.terminate()
                with suppress(subprocess.TimeoutExpired):
                    process.wait(5)
            if process.poll() is None:
                process.kill()
                process.wait()


def _watch_for_token(socket: ClientConnection, url: str, hosts: set[str]) -> tuple[str, str]:
    ids = itertools.count(1)

    def send(method: str, session: str | None = None, **params: object) -> None:
        message = {"id": next(ids), "method": method, "params": params}
        if session:
            message["sessionId"] = session
        socket.send(json.dumps(message))

    # New tabs and frames start paused, so that none of their requests are missed.
    auto_attach = {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True}
    send("Target.setAutoAttach", **auto_attach)
    opened = False
    pages: set[str] = set()

    for raw in socket:
        message = json.loads(raw)
        params = message.get("params", {})
        match message.get("method"):
            case "Target.attachedToTarget":
                session = params["sessionId"]
                # LMSes show CodeGrade in a frame, which is a separate target inside the page.
                send("Target.setAutoAttach", session, **auto_attach)
                send("Network.enable", session)
                send("Runtime.runIfWaitingForDebugger", session)
                if params["targetInfo"]["type"] == "page":
                    pages.add(session)
                    if not opened:
                        opened = True
                        send("Page.navigate", session, url=url)
            case "Target.detachedFromTarget":
                if params["sessionId"] in pages:
                    pages.remove(params["sessionId"])
                    if not pages:
                        break  # On macOS the browser keeps running without windows.
            case "Network.requestWillBeSent":
                request = params["request"]
                if token := session_token(request["url"], request["headers"], hosts):
                    return token, f"https://{urlsplit(request['url']).netloc}"
    raise BrowserError("the browser was closed before you were logged in")


def log_in_with_browser(url: str, hosts: set[str], *flags: str) -> tuple[str, str]:
    """Open url, wait until the user is logged in, and return the token and its host."""
    executable = find_browser()
    if not executable:
        raise BrowserError("no Chrome, Chromium, Edge, Brave or Vivaldi found")
    try:
        with _open_browser(executable, *flags) as socket:
            return _watch_for_token(socket, url, hosts)
    except ConnectionClosed:
        raise BrowserError("the browser was closed before you were logged in") from None
    except (OSError, WebSocketException) as exc:
        raise BrowserError(f"could not control the browser ({exc})") from exc
