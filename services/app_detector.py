"""Application detection service."""

import os
import subprocess
from pathlib import Path
from typing import List, Dict, Optional, Callable
from datetime import datetime

from utils.registry_utils import enumerate_uninstall_entries
from utils.file_utils import get_folder_size, format_size
from utils.process_utils import find_processes_by_name


class AppDetector:
    """Detects installed applications from multiple sources."""

    COMMON_PATHS = [
        os.environ.get("ProgramFiles", "C:\\Program Files"),
        os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
    ]

    APPDATA_PATHS = [
        os.environ.get("APPDATA", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]

    def __init__(self, config=None):
        self.config = config
        self._apps: Dict[str, dict] = {}
        self._scan_progress_callback: Optional[Callable] = None

    def set_progress_callback(self, callback: Callable) -> None:
        self._scan_progress_callback = callback

    def _report_progress(self, current: int, total: int, message: str) -> None:
        if self._scan_progress_callback:
            self._scan_progress_callback(current, total, message)

    def scan_all(self) -> List[Dict]:
        """Scan all sources for installed applications."""
        self._apps.clear()
        self._scan_registry()
        self._scan_program_files()
        self._scan_store_apps()
        self._scan_portable_apps()
        self._enrich_app_data()
        return list(self._apps.values())

    def _scan_registry(self) -> None:
        self._report_progress(1, 5, "Scanning registry...")
        for entry in enumerate_uninstall_entries():
            name = entry["name"]
            if name not in self._apps:
                self._apps[name] = {
                    **entry,
                    "cache_size": 0,
                    "cache_size_formatted": "0 B",
                    "last_used": "",
                    "is_running": False,
                    "cleanup_score": 0,
                    "associated_folders": [],
                    "data_folders": [],
                }

    def _scan_program_files(self) -> None:
        self._report_progress(2, 5, "Scanning Program Files...")
        for base in self.COMMON_PATHS:
            if not os.path.isdir(base):
                continue
            try:
                for item in os.listdir(base):
                    full_path = os.path.join(base, item)
                    if os.path.isdir(full_path):
                        if item not in self._apps:
                            self._apps[item] = {
                                "name": item,
                                "version": "Unknown",
                                "publisher": "Unknown",
                                "install_location": full_path,
                                "uninstall_string": "",
                                "source": "program_files",
                                "cache_size": 0,
                                "cache_size_formatted": "0 B",
                                "last_used": "",
                                "is_running": False,
                                "cleanup_score": 0,
                                "associated_folders": [full_path],
                                "data_folders": [],
                            }
            except PermissionError:
                continue

    def _scan_store_apps(self) -> None:
        self._report_progress(3, 5, "Scanning Microsoft Store apps...")
        try:
            result = subprocess.run(
                ["powershell", "-Command",
                 "Get-AppxPackage | Select-Object Name, Version, Publisher, InstallLocation | ConvertTo-Json"],
                capture_output=True, text=True, timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if result.returncode == 0 and result.stdout.strip():
                import json
                data = json.loads(result.stdout)
                if isinstance(data, dict):
                    data = [data]
                for app in data:
                    name = app.get("Name", "").split("_")[0] if app.get("Name") else ""
                    if name and name not in self._apps:
                        self._apps[name] = {
                            "name": name,
                            "version": app.get("Version", "Unknown"),
                            "publisher": app.get("Publisher", "Microsoft Store"),
                            "install_location": app.get("InstallLocation", ""),
                            "uninstall_string": f"powershell Remove-AppxPackage {app.get('Name', '')}",
                            "source": "store",
                            "cache_size": 0,
                            "cache_size_formatted": "0 B",
                            "last_used": "",
                            "is_running": False,
                            "cleanup_score": 0,
                            "associated_folders": [],
                            "data_folders": [],
                        }
        except Exception:
            pass

    def _scan_portable_apps(self) -> None:
        self._report_progress(4, 5, "Scanning portable apps...")
        portable_dirs = [
            os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"),
            os.path.join(os.environ.get("USERPROFILE", ""), "Downloads"),
            "D:\\Portable",
            "E:\\Portable",
        ]
        for base in portable_dirs:
            if not os.path.isdir(base):
                continue
            try:
                for item in os.listdir(base):
                    full_path = os.path.join(base, item)
                    if os.path.isdir(full_path):
                        exe_files = list(Path(full_path).glob("*.exe"))
                        if exe_files and item not in self._apps:
                            self._apps[item] = {
                                "name": item,
                                "version": "Portable",
                                "publisher": "Unknown",
                                "install_location": full_path,
                                "uninstall_string": "",
                                "source": "portable",
                                "cache_size": 0,
                                "cache_size_formatted": "0 B",
                                "last_used": "",
                                "is_running": False,
                                "cleanup_score": 0,
                                "associated_folders": [full_path],
                                "data_folders": [],
                            }
            except PermissionError:
                continue

    def _enrich_app_data(self) -> None:
        self._report_progress(5, 5, "Analyzing app data...")
        total = len(self._apps)
        for i, (name, app) in enumerate(self._apps.items()):
            app["is_running"] = len(find_processes_by_name(name)) > 0
            folders = self._find_associated_folders(name, app.get("install_location", ""))
            app["associated_folders"] = folders
            app["data_folders"] = self._find_data_folders(name)

            cache_size = 0
            for folder in folders + app["data_folders"]:
                if os.path.isdir(folder):
                    cache_size += get_folder_size(folder)
            app["cache_size"] = cache_size
            app["cache_size_formatted"] = format_size(cache_size)
            app["cleanup_score"] = self._calculate_cleanup_score(app)

    def _find_associated_folders(self, name: str, install_loc: str) -> List[str]:
        folders = []
        if install_loc and os.path.isdir(install_loc):
            folders.append(install_loc)

        name_variants = [
            name,
            name.replace(" ", ""),
            name.lower(),
            name.replace(" ", "").lower(),
        ]

        search_bases = self.APPDATA_PATHS + self.COMMON_PATHS
        for base in search_bases:
            if not os.path.isdir(base):
                continue
            try:
                for item in os.listdir(base):
                    for variant in name_variants:
                        if variant.lower() in item.lower():
                            full = os.path.join(base, item)
                            if os.path.isdir(full) and full not in folders:
                                folders.append(full)
            except PermissionError:
                continue
        return folders

    def _find_data_folders(self, name: str) -> List[str]:
        data_folders = []
        cache_patterns = ["Cache", "cache", "Temp", "temp", "Logs", "logs", "CrashDumps"]
        for base in self.APPDATA_PATHS:
            if not os.path.isdir(base):
                continue
            for variant in [name, name.replace(" ", ""), name.lower()]:
                app_dir = os.path.join(base, variant)
                if os.path.isdir(app_dir):
                    for pattern in cache_patterns:
                        cache_dir = os.path.join(app_dir, pattern)
                        if os.path.isdir(cache_dir):
                            data_folders.append(cache_dir)
                    local_cache = os.path.join(app_dir, "Local Cache")
                    if os.path.isdir(local_cache):
                        data_folders.append(local_cache)
        return data_folders

    def _calculate_cleanup_score(self, app: dict) -> int:
        score = 0
        if app.get("cache_size", 0) > 100 * 1024 * 1024:
            score += 30
        if app.get("cache_size", 0) > 500 * 1024 * 1024:
            score += 20
        if len(app.get("data_folders", [])) > 2:
            score += 15
        if not app.get("is_running"):
            score += 10
        if app.get("source") == "portable":
            score += 5
        return min(score, 100)

    def get_app(self, name: str) -> Optional[Dict]:
        return self._apps.get(name)

    def search_apps(self, query: str) -> List[Dict]:
        query = query.lower()
        return [app for app in self._apps.values() if query in app["name"].lower()]

    @property
    def app_count(self) -> int:
        return len(self._apps)

    @property
    def total_cache_size(self) -> int:
        return sum(app.get("cache_size", 0) for app in self._apps.values())
