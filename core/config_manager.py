"""Configuration manager with nested key support and persistence."""

import json
import os
import shutil
from pathlib import Path
from typing import Any, Optional
from copy import deepcopy


class ConfigManager:
    """Manages application configuration with import/export support."""

    DEFAULT_CONFIG = {
        "ui": {
            "theme": "dark",
            "accent_color": "#3B82F6",
            "secondary_color": "#6366F1",
            "background_color": "#0F172A",
            "surface_color": "#1E293B",
            "text_color": "#F1F5F9",
            "sidebar_width": 240,
            "sidebar_collapsed": False,
            "view_mode": "grid",
            "window_transparency": 1.0,
            "font_family": "Segoe UI",
            "font_size": 10,
            "animations_enabled": True,
            "icon_pack": "default",
            "custom_qss": "",
        },
        "safety": {
            "safe_delete_mode": True,
            "create_restore_point": True,
            "backup_before_delete": True,
            "require_confirmation": True,
            "protected_folders": [
                "C:\\Windows",
                "C:\\Program Files",
                "C:\\Program Files (x86)",
            ],
            "protected_apps": ["explorer", "winlogon", "csrss", "svchost"],
        },
        "cleaning": {
            "system_temp": True,
            "user_temp": True,
            "prefetch": False,
            "recycle_bin": True,
            "event_logs": False,
            "windows_update_cache": False,
            "delivery_optimization": False,
            "thumbnail_cache": True,
            "memory_dumps": True,
            "dns_cache": True,
        },
        "browser": {
            "chrome": {"cache": True, "cookies": False, "history": False, "sessions": False},
            "edge": {"cache": True, "cookies": False, "history": False, "sessions": False},
            "firefox": {"cache": True, "cookies": False, "history": False, "sessions": False},
            "brave": {"cache": True, "cookies": False, "history": False, "sessions": False},
            "opera": {"cache": True, "cookies": False, "history": False, "sessions": False},
        },
        "ram": {
            "auto_optimize_threshold_mb": 4096,
            "kill_idle_processes": False,
            "compress_memory": True,
            "adjust_priorities": False,
        },
        "automation": {
            "enabled": True,
            "startup_cleanup": False,
            "watchdog_mode": False,
            "junk_threshold_gb": 5.0,
            "default_profile": "default",
        },
        "logging": {
            "level": "INFO",
            "max_log_size_mb": 50,
            "export_format": "json",
        },
        "apps": {},
    }

    def __init__(self, config_dir: Optional[str] = None):
        self.config_dir = Path(config_dir or Path(__file__).parent.parent / "configs")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.config_dir / "config.json"
        self._config = deepcopy(self.DEFAULT_CONFIG)
        self.load()

    def load(self) -> None:
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                self._merge_config(self._config, loaded)
            except (json.JSONDecodeError, OSError):
                pass

    def save(self) -> None:
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self._config, f, indent=2)

    def _merge_config(self, base: dict, override: dict) -> None:
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        parts = key.split(".")
        obj = self._config
        for part in parts:
            if isinstance(obj, dict) and part in obj:
                obj = obj[part]
            else:
                return default
        return obj

    def set(self, key: str, value: Any, save: bool = True) -> None:
        parts = key.split(".")
        obj = self._config
        for part in parts[:-1]:
            if part not in obj:
                obj[part] = {}
            obj = obj[part]
        obj[parts[-1]] = value
        if save:
            self.save()

    def get_app_config(self, app_name: str) -> dict:
        apps = self._config.setdefault("apps", {})
        if app_name not in apps:
            apps[app_name] = {
                "folders_to_clean": [],
                "exclude_folders": [],
                "custom_cache_locations": [],
                "custom_scripts": [],
                "ram_optimization": True,
                "uninstall_behavior": "standard",
                "reinstall_source": "",
                "cleanup_priority": "normal",
                "automation_rules": [],
                "backup_before_delete": True,
            }
        return apps[app_name]

    def export_config(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._config, f, indent=2)

    def import_config(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        self._config = deepcopy(self.DEFAULT_CONFIG)
        self._merge_config(self._config, loaded)
        self.save()

    def export_theme(self, path: str) -> None:
        theme = {"ui": self._config.get("ui", {})}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(theme, f, indent=2)

    def import_theme(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            theme = json.load(f)
        if "ui" in theme:
            self._config["ui"].update(theme["ui"])
            self.save()

    @property
    def all(self) -> dict:
        return deepcopy(self._config)
