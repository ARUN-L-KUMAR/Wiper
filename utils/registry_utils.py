"""Windows registry utility functions."""

import winreg
import os
from typing import List, Dict, Optional, Generator


UNINSTALL_KEYS = [
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
]


def read_registry_value(hive, key_path: str, value_name: str, default=None):
    """Read a single registry value."""
    try:
        with winreg.OpenKey(hive, key_path) as key:
            value, _ = winreg.QueryValueEx(key, value_name)
            return value
    except (OSError, FileNotFoundError):
        return default


def enumerate_uninstall_entries() -> Generator[Dict, None, None]:
    """Enumerate all installed applications from registry."""
    seen = set()
    for hive, key_path in UNINSTALL_KEYS:
        try:
            with winreg.OpenKey(hive, key_path) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        subkey_name = winreg.EnumKey(key, i)
                        with winreg.OpenKey(key, subkey_name) as subkey:
                            name = _read_value(subkey, "DisplayName")
                            if not name or name in seen:
                                continue
                            seen.add(name)

                            install_loc = _read_value(subkey, "InstallLocation") or ""
                            uninstall_str = _read_value(subkey, "UninstallString") or ""
                            quiet_uninstall = _read_value(subkey, "QuietUninstallString") or ""

                            yield {
                                "name": name,
                                "version": _read_value(subkey, "DisplayVersion") or "Unknown",
                                "publisher": _read_value(subkey, "Publisher") or "Unknown",
                                "install_location": install_loc,
                                "uninstall_string": uninstall_str,
                                "quiet_uninstall_string": quiet_uninstall,
                                "install_date": _read_value(subkey, "InstallDate") or "",
                                "source": "registry",
                                "registry_key": f"{key_path}\\{subkey_name}",
                            }
                    except OSError:
                        continue
        except OSError:
            continue


def _read_value(key, name: str) -> Optional[str]:
    try:
        value, _ = winreg.QueryValueEx(key, name)
        return str(value) if value else None
    except OSError:
        return None


def find_app_registry_entries(app_name: str) -> List[Dict]:
    """Find registry entries related to an application."""
    entries = []
    search_paths = [
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"),
    ]
    app_lower = app_name.lower()

    for hive, base_path in search_paths:
        _search_registry(hive, base_path, app_lower, entries, max_depth=4)

    return entries


def _search_registry(hive, path: str, search: str, results: list, depth: int = 0, max_depth: int = 4):
    if depth > max_depth:
        return
    try:
        with winreg.OpenKey(hive, path) as key:
            key_name = path.split("\\")[-1]
            if search in key_name.lower():
                results.append({"path": path, "hive": hive})

            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    subkey = winreg.EnumKey(key, i)
                    _search_registry(hive, f"{path}\\{subkey}", search, results, depth + 1, max_depth)
                except OSError:
                    continue
    except OSError:
        pass


def delete_registry_key(hive, key_path: str) -> bool:
    """Delete a registry key (non-recursive safe wrapper)."""
    try:
        parent_path, _, key_name = key_path.rpartition("\\")
        with winreg.OpenKey(hive, parent_path, 0, winreg.KEY_ALL_ACCESS) as parent:
            winreg.DeleteKey(parent, key_name)
        return True
    except OSError:
        return False
