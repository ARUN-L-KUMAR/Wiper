"""System and per-app clean target definitions."""

import os
from typing import Callable, List, Optional

from .constants import (
    APPDATA, LOCALAPPDATA, PROGRAMDATA, TEMP, WINDIR,
)
from .models import AppEntry, CleanTarget
from .utils import file_size, folder_size, fmt_size

_CACHE_SUBS = (
    "Cache", "cache", "Caches", "CachedData",
    "Temp", "temp", "Logs", "logs",
    "CrashReports", "Crashes", "CrashDumps",
    "GPUCache", "Code Cache", "blob_storage",
    "ShaderCache", "DawnCache", "startupCache",
)


def build_app_targets(app: AppEntry) -> List[CleanTarget]:
    """Auto-detect cache/log/temp folders for one installed app."""
    name = app.display_name
    short = name.split()[0]
    found: set = set()
    targets: List[CleanTarget] = []

    bases = [
        os.path.join(LOCALAPPDATA, name),
        os.path.join(LOCALAPPDATA, short),
        os.path.join(APPDATA, name),
        os.path.join(APPDATA, short),
        os.path.join(TEMP, name),
        os.path.join(TEMP, short),
    ]
    if app.install_location:
        bases.append(app.install_location)

    for base in bases:
        if not base:
            continue
        for sub in _CACHE_SUBS:
            candidate = os.path.join(base, sub)
            if os.path.isdir(candidate) and candidate not in found:
                found.add(candidate)
                targets.append(CleanTarget(
                    label=f"{sub}: {candidate}",
                    path=candidate,
                    kind="folder_contents",
                    size_bytes=folder_size(candidate),
                ))
    return targets


def _build_browser_targets() -> List[CleanTarget]:
    browsers = {
        "Chrome — Cache":
            os.path.join(LOCALAPPDATA, "Google", "Chrome",
                         "User Data", "Default", "Cache"),
        "Chrome — GPUCache":
            os.path.join(LOCALAPPDATA, "Google", "Chrome",
                         "User Data", "Default", "GPUCache"),
        "Chrome — Code Cache":
            os.path.join(LOCALAPPDATA, "Google", "Chrome",
                         "User Data", "Default", "Code Cache"),
        "Edge — Cache":
            os.path.join(LOCALAPPDATA, "Microsoft", "Edge",
                         "User Data", "Default", "Cache"),
        "Edge — GPUCache":
            os.path.join(LOCALAPPDATA, "Microsoft", "Edge",
                         "User Data", "Default", "GPUCache"),
        "Edge — Code Cache":
            os.path.join(LOCALAPPDATA, "Microsoft", "Edge",
                         "User Data", "Default", "Code Cache"),
        "Firefox — Profiles":
            os.path.join(LOCALAPPDATA, "Mozilla", "Firefox", "Profiles"),
        "Brave — Cache":
            os.path.join(LOCALAPPDATA, "BraveSoftware",
                         "Brave-Browser", "User Data", "Default", "Cache"),
        "Opera — Cache":
            os.path.join(APPDATA, "Opera Software", "Opera Stable", "Cache"),
        "Vivaldi — Cache":
            os.path.join(LOCALAPPDATA, "Vivaldi",
                         "User Data", "Default", "Cache"),
    }
    targets = []
    for label, path in browsers.items():
        if os.path.exists(path):
            kind = "firefox_cache" if "Firefox" in label else "folder_contents"
            targets.append(CleanTarget(label, path, kind, folder_size(path)))
    return targets


def _build_custom_targets(paths: List[str]) -> List[CleanTarget]:
    targets: List[CleanTarget] = []
    seen: set = set()
    for raw in paths or []:
        if not raw:
            continue
        p = os.path.expandvars(raw).strip().strip('"')
        if not p or p in seen:
            continue
        seen.add(p)
        size = 0
        if os.path.isdir(p):
            size = folder_size(p)
        elif os.path.isfile(p):
            size = file_size(p)
        targets.append(CleanTarget(
            label=f"Custom Path: {p}",
            path=p,
            kind="path",
            size_bytes=size,
        ))
    return targets


def get_system_targets(custom_paths: Optional[List[str]] = None) -> dict:
    """Returns { category_label: [CleanTarget, ...] } for built-in categories."""
    w = WINDIR

    targets = {
        "Windows Temp": [
            CleanTarget("Windows\\Temp",
                        os.path.join(w, "Temp"), "folder_contents"),
            CleanTarget("User %TEMP%",
                        TEMP, "folder_contents"),
            CleanTarget("Windows Prefetch",
                        os.path.join(w, "Prefetch"), "folder_contents"),
            CleanTarget("Recent Files list",
                        os.path.join(APPDATA, "Microsoft", "Windows", "Recent"),
                        "folder_contents"),
        ],
        "Windows Update Cache": [
            CleanTarget("SoftwareDistribution\\Download",
                        os.path.join(w, "SoftwareDistribution", "Download"),
                        "folder_contents"),
            CleanTarget("SoftwareDistribution DataStore Logs",
                        os.path.join(w, "SoftwareDistribution",
                                     "DataStore", "Logs"),
                        "folder_contents"),
            CleanTarget("WinSxS component cleanup (DISM — takes a few minutes)",
                        "", "action"),
        ],
        "Browser Cache": _build_browser_targets(),
        "Recycle Bin": [
            CleanTarget("Recycle Bin — all drives", "", "action"),
        ],
        "Event Logs": [
            CleanTarget("All Windows Event Logs (wevtutil)", "", "action"),
        ],
        "Thumbnail & Icon Cache": [
            CleanTarget("Explorer thumbnail DB",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "Explorer"),
                        "folder_contents"),
        ],
        "DNS Cache": [
            CleanTarget("DNS resolver cache (ipconfig /flushdns)", "", "action"),
        ],
        "Font Cache": [
            CleanTarget("FontCache (user)",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "FontCache"),
                        "folder_contents"),
            CleanTarget("FontCache (LocalService)",
                        os.path.join(w, "ServiceProfiles", "LocalService",
                                     "AppData", "Local", "FontCache"),
                        "folder_contents"),
        ],
        "Delivery Optimization": [
            CleanTarget("Delivery Optimization cache",
                        os.path.join(w, "SoftwareDistribution",
                                     "DeliveryOptimization"),
                        "folder_contents"),
        ],
        "RAM Optimization": [
            CleanTarget("Empty process working sets (standby RAM)", "", "action"),
        ],
        "Windows Error Reporting": [
            CleanTarget("WER ReportQueue (user)",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "WER", "ReportQueue"),
                        "folder_contents"),
            CleanTarget("WER ReportArchive (user)",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "WER", "ReportArchive"),
                        "folder_contents"),
            CleanTarget("WER ReportQueue (system)",
                        os.path.join(PROGRAMDATA, "Microsoft",
                                     "Windows", "WER", "ReportQueue"),
                        "folder_contents"),
        ],
        "Microsoft Teams Cache": [
            CleanTarget("Teams Cache",
                        os.path.join(APPDATA, "Microsoft", "Teams", "Cache"),
                        "folder_contents"),
            CleanTarget("Teams blob_storage",
                        os.path.join(APPDATA, "Microsoft",
                                     "Teams", "blob_storage"),
                        "folder_contents"),
            CleanTarget("Teams GPUCache",
                        os.path.join(APPDATA, "Microsoft", "Teams", "GPUCache"),
                        "folder_contents"),
            CleanTarget("Teams logs",
                        os.path.join(APPDATA, "Microsoft", "Teams", "logs"),
                        "folder_contents"),
        ],
        "Crash Dumps": [
            CleanTarget("User crash dumps",
                        os.path.join(LOCALAPPDATA, "CrashDumps"),
                        "folder_contents"),
            CleanTarget("Windows Minidump",
                        os.path.join(w, "Minidump"),
                        "folder_contents"),
        ],
    }

    custom = _build_custom_targets(custom_paths or [])
    if custom:
        targets["Custom Paths"] = custom
    return targets


def scan_system_sizes(sys_targets: dict,
                      log_cb: Optional[Callable] = None) -> None:
    for _cat, tlist in sys_targets.items():
        for t in tlist:
            if t.path and os.path.isdir(t.path):
                t.size_bytes = folder_size(t.path)
                if log_cb:
                    log_cb(f"  {t.label}: {fmt_size(t.size_bytes)}", "info")
