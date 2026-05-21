"""Default configuration and persistence."""

import json
import os

from .constants import CONFIG_PATH, LOCALAPPDATA

DEFAULT_CONFIG: dict = {
    "version": 4,
    "system": {
        "Windows Temp": True,
        "Windows Update Cache": True,
        "Browser Cache": True,
        "Recycle Bin": True,
        "Event Logs": False,
        "Thumbnail & Icon Cache": True,
        "DNS Cache": True,
        "Font Cache": False,
        "Delivery Optimization": True,
        "RAM Optimization": True,
        "Windows Error Reporting": True,
        "Microsoft Teams Cache": True,
        "Crash Dumps": False,
        "Custom Paths": True,
    },
    "log_path": os.path.join(LOCALAPPDATA, "WinCleaner", "cleaner.log"),
    "app_overrides": {},
    "custom_paths": [],
}


def load_config(path: str = CONFIG_PATH) -> dict:
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            return {
                "version": saved.get("version", 1),
                "system": {**DEFAULT_CONFIG["system"],
                           **saved.get("system", {})},
                "log_path": saved.get("log_path",
                                      DEFAULT_CONFIG["log_path"]),
                "app_overrides": saved.get("app_overrides", {}),
                "custom_paths": saved.get("custom_paths", []),
            }
        except Exception:
            pass
    return {
        "version": DEFAULT_CONFIG["version"],
        "system": dict(DEFAULT_CONFIG["system"]),
        "log_path": DEFAULT_CONFIG["log_path"],
        "app_overrides": {},
        "custom_paths": [],
    }


def save_config(cfg: dict, path: str = CONFIG_PATH) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
    except Exception:
        pass
