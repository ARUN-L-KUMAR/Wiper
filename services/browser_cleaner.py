"""Browser data cleaning service."""

import os
import shutil
import sqlite3
import time
from typing import Dict, List, Tuple
from pathlib import Path

from utils.file_utils import get_folder_size, safe_delete, format_size
from utils.process_utils import kill_process


class BrowserCleaner:
    """Clean browser cache, cookies, history, and other data."""

    BROWSERS = {
        "chrome": {
            "name": "Google Chrome",
            "process": "chrome",
            "data_path": lambda: os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "User Data"
            ),
            "profiles": ["Default", "Profile 1", "Profile 2", "Profile 3"],
        },
        "edge": {
            "name": "Microsoft Edge",
            "process": "msedge",
            "data_path": lambda: os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data"
            ),
            "profiles": ["Default", "Profile 1"],
        },
        "firefox": {
            "name": "Mozilla Firefox",
            "process": "firefox",
            "data_path": lambda: os.path.join(
                os.environ.get("APPDATA", ""), "Mozilla", "Firefox", "Profiles"
            ),
            "profiles": None,
        },
        "brave": {
            "name": "Brave",
            "process": "brave",
            "data_path": lambda: os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "BraveSoftware", "Brave-Browser", "User Data"
            ),
            "profiles": ["Default"],
        },
        "opera": {
            "name": "Opera",
            "process": "opera",
            "data_path": lambda: os.path.join(
                os.environ.get("APPDATA", ""), "Opera Software", "Opera Stable"
            ),
            "profiles": None,
        },
    }

    CACHE_ITEMS = {
        "cache": ["Cache", "Code Cache", "GPUCache", "Service Worker/CacheStorage"],
        "cookies": ["Cookies", "Network/Cookies"],
        "history": ["History", "places.sqlite"],
        "sessions": ["Sessions", "Session Storage", "Current Session", "Last Session"],
        "downloads": ["History"],
        "autofill": ["Web Data"],
        "extension_cache": ["Extensions", "Local Extension Settings"],
    }

    def __init__(self, config=None, db=None):
        self.config = config
        self.db = db
        self._junk_cache: tuple[float, Dict] | None = None
        self._junk_cache_ttl_sec: float = 300.0
        self._installed_cache: tuple[float, List[Dict]] | None = None
        self._installed_cache_ttl_sec: float = 120.0

    def get_installed_browsers(self, force: bool = False) -> List[Dict]:
        """Detect installed browsers (cached to avoid repeated full-directory size scans)."""
        now = time.monotonic()
        if (
            not force
            and self._installed_cache is not None
            and (now - self._installed_cache[0]) < self._installed_cache_ttl_sec
        ):
            return self._installed_cache[1]

        installed = []
        for key, info in self.BROWSERS.items():
            data_path = info["data_path"]()
            if os.path.isdir(data_path):
                cache_size = get_folder_size(data_path)
                from utils.process_utils import find_processes_by_name
                installed.append({
                    "id": key,
                    "name": info["name"],
                    "data_path": data_path,
                    "cache_size": cache_size,
                    "cache_size_formatted": format_size(cache_size),
                    "is_running": len(find_processes_by_name(info["process"])) > 0,
                })
        self._installed_cache = (now, installed)
        return installed

    def analyze_browser_junk(self, force: bool = False) -> Dict:
        """Analyze junk across all browsers (cached; use force=True for fresh scan)."""
        now = time.monotonic()
        if (
            not force
            and self._junk_cache is not None
            and (now - self._junk_cache[0]) < self._junk_cache_ttl_sec
        ):
            return self._junk_cache[1]

        total = 0
        browsers = {}
        for key, info in self.BROWSERS.items():
            data_path = info["data_path"]()
            if os.path.isdir(data_path):
                size = get_folder_size(data_path)
                browsers[key] = {"name": info["name"], "size": size, "formatted": format_size(size)}
                total += size
        result = {"total_size": total, "total_formatted": format_size(total), "browsers": browsers}
        self._junk_cache = (now, result)
        return result

    def clean_browser(self, browser_id: str, options: Dict = None) -> Dict:
        """Clean specific browser data."""
        if browser_id not in self.BROWSERS:
            return {"error": f"Unknown browser: {browser_id}"}

        browser = self.BROWSERS[browser_id]
        options = options or {}

        if self.config:
            config_opts = self.config.get(f"browser.{browser_id}", {})
            options = {**config_opts, **options}

        results = {"total_freed": 0, "actions": [], "errors": []}

        from utils.process_utils import kill_process
        killed, _ = kill_process(browser["process"])
        if killed:
            results["actions"].append({"action": "kill_process", "count": killed})

        data_path = browser["data_path"]()
        if not os.path.isdir(data_path):
            return {"error": "Browser data not found"}

        if browser_id == "firefox":
            results = self._clean_firefox(data_path, options, results)
        else:
            results = self._clean_chromium(data_path, browser.get("profiles", ["Default"]), options, results)

        results["total_freed_formatted"] = format_size(results["total_freed"])
        if self.db:
            self.db.log_cleanup("browser_clean", browser_id, results["total_freed"])
        self._junk_cache = None
        self._installed_cache = None
        return results

    def _clean_chromium(self, data_path: str, profiles: List[str], options: Dict, results: Dict) -> Dict:
        for profile in profiles:
            profile_path = os.path.join(data_path, profile)
            if not os.path.isdir(profile_path):
                continue

            for option, enabled in options.items():
                if not enabled or option not in self.CACHE_ITEMS:
                    continue
                for item in self.CACHE_ITEMS[option]:
                    target = os.path.join(profile_path, item)
                    if os.path.exists(target):
                        size = get_folder_size(target) if os.path.isdir(target) else os.path.getsize(target)
                        success, msg = safe_delete(target)
                        if success:
                            results["total_freed"] += size
                            results["actions"].append({"item": item, "profile": profile, "freed": size})
                        else:
                            results["errors"].append(msg)
        return results

    def _clean_firefox(self, data_path: str, options: Dict, results: Dict) -> Dict:
        for profile_dir in os.listdir(data_path):
            profile_path = os.path.join(data_path, profile_dir)
            if not os.path.isdir(profile_path):
                continue

            firefox_items = {
                "cache": ["cache2", "startupCache", "OfflineCache"],
                "cookies": ["cookies.sqlite"],
                "history": ["places.sqlite"],
                "sessions": ["sessionstore.jsonlz4", "sessionstore-backups"],
            }

            for option, enabled in options.items():
                if not enabled or option not in firefox_items:
                    continue
                for item in firefox_items[option]:
                    target = os.path.join(profile_path, item)
                    if os.path.exists(target):
                        size = get_folder_size(target) if os.path.isdir(target) else os.path.getsize(target)
                        success, msg = safe_delete(target)
                        if success:
                            results["total_freed"] += size
                            results["actions"].append({"item": item, "freed": size})
                        else:
                            results["errors"].append(msg)
        return results

    def clean_all_browsers(self, options: Dict = None) -> Dict:
        """Clean all installed browsers."""
        total_results = {"total_freed": 0, "browsers": {}, "errors": []}
        for browser in self.get_installed_browsers():
            result = self.clean_browser(browser["id"], options)
            total_results["browsers"][browser["id"]] = result
            total_results["total_freed"] += result.get("total_freed", 0)
            total_results["errors"].extend(result.get("errors", []))
        total_results["total_freed_formatted"] = format_size(total_results["total_freed"])
        self._junk_cache = None
        self._installed_cache = None
        return total_results
