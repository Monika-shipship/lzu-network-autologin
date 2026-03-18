from __future__ import annotations

import os
from pathlib import Path
import sys

APP_DIR_NAME = "LZU Auto Login"
CONFIG_FILENAME = "settings.local.json"
LOG_FILENAME = "lzu-autologin.log"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def app_data_root() -> Path:
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return Path(local_appdata) / APP_DIR_NAME
    return Path.home() / "AppData" / "Local" / APP_DIR_NAME


def legacy_config_path() -> Path:
    return repo_root() / "config" / CONFIG_FILENAME


def legacy_log_path() -> Path:
    return repo_root() / "logs" / LOG_FILENAME


def packaged_executable_path() -> Path:
    if is_frozen():
        return Path(sys.executable)
    return repo_root() / "dist" / "lzu-autologin.exe"


def default_config_path() -> Path:
    if not is_frozen():
        legacy_path = legacy_config_path()
        if legacy_path.exists():
            return legacy_path
    return app_data_root() / "config" / CONFIG_FILENAME


def default_log_path() -> Path:
    if not is_frozen():
        legacy_path = legacy_log_path()
        if legacy_path.exists():
            return legacy_path
    return app_data_root() / "logs" / LOG_FILENAME
