"""Terminal input and output: key reading, styling and in-place redrawing."""

from __future__ import annotations

import codecs
import os
import re
import shutil
import sys
import threading
import unicodedata
from collections import deque

if os.name == "nt":
    import msvcrt
else:
    import select
    import termios
    import tty

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
CYAN = "\033[36m"

_ANSI = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
_ESCAPE_SEQUENCE = re.compile(r"\033(?:\[[0-9;]*[A-Za-z~]|O[A-Za-z])")

_ESCAPE_KEYS = {
    "[A": "up",
    "OA": "up",
    "[B": "down",
    "OB": "down",
    "[5~": "pageup",
    "[6~": "pagedown",
}
_CONTROL_KEYS = {
    "\r": "enter",
    "\n": "enter",
    "\t": "tab",
    "\x7f": "backspace",
    "\b": "backspace",
    "\x0e": "down",
    "\x10": "up",
    "\x15": "clear",
    "\x17": "delete-word",
    "\x1b": "escape",
}
_WINDOWS_KEYS = {"H": "up", "P": "down", "I": "pageup", "Q": "pagedown"}


def setup() -> None:
    if os.name == "nt":
        os.system("")  # Turns on ANSI escape handling in older consoles.
        sys.stdout.reconfigure(encoding="utf-8")


def style(text: str, *codes: str) -> str:
    if not text or os.environ.get("NO_COLOR"):
        return text
    return "".join(codes) + text + RESET


def _char_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in "WF" else 1


def truncate(text: str, width: int) -> str:
    """Cut styled text to a number of columns, without splitting escape codes."""
    plain = _ANSI.sub("", text)
    if sum(map(_char_width, plain)) <= width:
        return text
    result, used, position = [], 0, 0
    while position < len(text):
        if escape := _ANSI.match(text, position):
            result.append(escape.group())
            position = escape.end()
            continue
        used += _char_width(text[position])
        if used > width - 1:
            break
        result.append(text[position])
        position += 1
    return "".join(result) + "…" + ("" if os.environ.get("NO_COLOR") else RESET)


def parse_keys(text: str) -> list[str]:
    """Split raw input into key names and printable characters."""
    keys = []
    position = 0
    while position < len(text):
        if sequence := _ESCAPE_SEQUENCE.match(text, position):
            if key := _ESCAPE_KEYS.get(sequence.group()[1:]):
                keys.append(key)
            position = sequence.end()
            continue
        char = text[position]
        if char in _CONTROL_KEYS:
            keys.append(_CONTROL_KEYS[char])
        elif char.isprintable():
            keys.append(char)
        position += 1
    return keys


class KeyReader:
    """Reads single key presses while active, then restores the terminal."""

    def __init__(self) -> None:
        self._pending: deque[str] = deque()
        self._decoder = codecs.getincrementaldecoder("utf-8")("ignore")

    def __enter__(self) -> KeyReader:
        if os.name != "nt":
            self._fd = sys.stdin.fileno()
            self._settings = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
        return self

    def __exit__(self, *_: object) -> None:
        if os.name != "nt":
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._settings)

    def read(self) -> str:
        while not self._pending:
            self._pending.extend(self._read_windows() if os.name == "nt" else self._read_posix())
        return self._pending.popleft()

    def _read_posix(self) -> list[str]:
        data = os.read(self._fd, 1024)
        if not data:
            raise EOFError
        # A lone escape byte is either the Esc key or the start of a sequence still arriving.
        if data.endswith(b"\033") and select.select([self._fd], [], [], 0.05)[0]:
            data += os.read(self._fd, 1024)
        return parse_keys(self._decoder.decode(data))

    def _read_windows(self) -> list[str]:
        char = msvcrt.getwch()
        if char in "\x00\xe0":
            key = _WINDOWS_KEYS.get(msvcrt.getwch())
            return [key] if key else []
        if char == "\x03":
            raise KeyboardInterrupt
        return parse_keys(char)


class Frame:
    """A block of lines that is redrawn in place and removed when done."""

    def __init__(self) -> None:
        self._height = 0

    def __enter__(self) -> Frame:
        sys.stdout.write("\033[?25l")
        return self

    def __exit__(self, *_: object) -> None:
        sys.stdout.write(self._rewind() + "\033[J\033[?25h")
        sys.stdout.flush()

    def _rewind(self) -> str:
        return f"\033[{self._height}A\r" if self._height else "\r"

    def draw(self, lines: list[str]) -> None:
        width = shutil.get_terminal_size().columns - 1
        body = "".join(truncate(line, width) + "\033[K\n" for line in lines)
        sys.stdout.write(self._rewind() + body + "\033[J")
        sys.stdout.flush()
        self._height = len(lines)


class Spinner:
    """Shows progress on one line, and clears that line at the end."""

    _FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, label: str) -> None:
        self._label = label
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._spin, daemon=True)

    def __enter__(self) -> Spinner:
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._done.set()
        self._thread.join()

    def _spin(self) -> None:
        with Frame() as frame:
            step = 0
            while True:
                symbol = self._FRAMES[step % len(self._FRAMES)]
                frame.draw([f"{style(symbol, CYAN)} {self._label}"])
                step += 1
                if self._done.wait(0.08):
                    return


def success(text: str) -> None:
    print(f"{style('✓', GREEN)} {text}")


def warn(text: str) -> None:
    print(f"{style('!', YELLOW)} {text}")


def error(text: str) -> None:
    print(f"{style('✗', RED)} {text}", file=sys.stderr)
