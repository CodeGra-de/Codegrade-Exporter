"""Remembers the last login details between runs. Passwords are never stored."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


def _path() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "codegrade-exporter" / "settings.json"


@dataclass
class Settings:
    tenant_id: str = ""
    username: str = ""

    @classmethod
    def load(cls) -> Settings:
        try:
            data = json.loads(_path().read_text(encoding="utf-8"))
            return cls(str(data.get("tenant_id", "")), str(data.get("username", "")))
        except (OSError, ValueError, AttributeError):
            return cls()

    def save(self) -> None:
        try:
            _path().parent.mkdir(parents=True, exist_ok=True)
            _path().write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            pass  # Only a convenience, so not worth failing an export over.
