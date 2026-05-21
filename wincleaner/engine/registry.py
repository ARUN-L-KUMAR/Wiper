"""Windows registry helpers and installed-app enumeration."""

import os
import winreg
from typing import List

from .constants import APPDATA, LOCALAPPDATA, TEMP
from .models import AppEntry, CleanTarget
from .targets import build_app_targets
from .utils import folder_size


def _reg_str(key, name: str, default: str = "") -> str:
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return str(val).strip()
    except OSError:
        return default


def enum_installed_apps() -> List[AppEntry]:
    """
    Enumerate all user-installed apps from three registry hives:
      HKLM 64-bit, HKLM 32-bit (WOW), HKCU.
    Windows system components and update entries are excluded.
    """
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    seen: set = set()
    apps: list = []

    for hive, reg_path in reg_paths:
        try:
            root = winreg.OpenKey(hive, reg_path)
        except OSError:
            continue

        idx = 0
        while True:
            try:
                sub_name = winreg.EnumKey(root, idx)
                idx += 1
            except OSError:
                break

            try:
                sub = winreg.OpenKey(root, sub_name)
            except OSError:
                continue

            try:
                display = _reg_str(sub, "DisplayName")
                if not display or display in seen:
                    continue
                if _reg_str(sub, "SystemComponent") == "1":
                    continue
                if display.startswith(
                        ("KB", "Update for", "Security Update",
                         "Hotfix", "Service Pack")):
                    continue

                seen.add(display)

                size_kb = 0
                try:
                    size_kb = int(_reg_str(sub, "EstimatedSize", "0") or "0")
                except ValueError:
                    pass

                safe = "".join(
                    c for c in sub_name.lower().replace(" ", "_")
                    if c.isalnum() or c == "_"
                )[:40] or f"app_{len(apps)}"

                app = AppEntry(
                    name=safe,
                    display_name=display,
                    publisher=_reg_str(sub, "Publisher"),
                    install_location=_reg_str(sub, "InstallLocation"),
                    uninstall_string=_reg_str(sub, "UninstallString"),
                    quiet_uninstall=_reg_str(sub, "QuietUninstallString"),
                    version=_reg_str(sub, "DisplayVersion"),
                    size_mb=round(size_kb / 1024, 1),
                )
                app.targets = build_app_targets(app)
                apps.append(app)
            except Exception:
                pass
            finally:
                try:
                    winreg.CloseKey(sub)
                except Exception:
                    pass

        try:
            winreg.CloseKey(root)
        except Exception:
            pass

    return sorted(apps, key=lambda a: a.display_name.lower())
