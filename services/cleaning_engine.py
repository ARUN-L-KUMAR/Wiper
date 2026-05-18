"""System and app cleaning engine."""

import os
import glob
import subprocess
from typing import Dict, List, Tuple, Callable, Optional
from pathlib import Path

from utils.file_utils import get_folder_size, safe_delete, format_size, is_protected_path
from utils.process_utils import flush_dns_cache, empty_recycle_bin
from utils.registry_utils import find_app_registry_entries


class CleaningEngine:
    """Core cleaning engine for system and application cleanup."""

    SYSTEM_TARGETS = {
        "system_temp": lambda: os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Temp"),
        "user_temp": lambda: os.environ.get("TEMP", ""),
        "prefetch": lambda: os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Prefetch"),
        "thumbnail_cache": lambda: os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Microsoft", "Windows", "Explorer"
        ),
        "memory_dumps": lambda: os.path.join(os.environ.get("LOCALAPPDATA", ""), "CrashDumps"),
        "windows_update_cache": lambda: os.path.join(
            os.environ.get("WINDIR", "C:\\Windows"), "SoftwareDistribution", "Download"
        ),
        "delivery_optimization": lambda: os.path.join(
            os.environ.get("WINDIR", "C:\\Windows"), "ServiceProfiles", "NetworkService",
            "AppData", "Local", "Microsoft", "Windows", "DeliveryOptimization", "Cache"
        ),
    }

    def __init__(self, config=None, db=None, safety=None):
        self.config = config
        self.db = db
        self.safety = safety
        self._progress_callback: Optional[Callable] = None

    def set_progress_callback(self, callback: Callable) -> None:
        self._progress_callback = callback

    def _report(self, current: int, total: int, message: str) -> None:
        if self._progress_callback:
            self._progress_callback(current, total, message)

    def clean_system(self, options: Dict = None) -> Dict:
        """Run system cleanup based on options."""
        if options is None:
            options = self._default_cleaning_options()
            if self.config:
                options = {k: self.config.get(f"cleaning.{k}", v) for k, v in options.items()}

        results = {"total_freed": 0, "actions": [], "errors": []}
        targets = list(self.SYSTEM_TARGETS.keys())
        total = len(targets) + 2

        for i, target in enumerate(targets):
            if not options.get(target, False):
                continue
            self._report(i, total, f"Cleaning {target}...")
            path = self.SYSTEM_TARGETS[target]()
            if path and os.path.isdir(path):
                freed, errors = self._clean_directory(path)
                results["total_freed"] += freed
                results["actions"].append({"target": target, "freed": freed})
                results["errors"].extend(errors)

        if options.get("recycle_bin"):
            self._report(len(targets), total, "Emptying recycle bin...")
            success, msg = empty_recycle_bin()
            results["actions"].append({"target": "recycle_bin", "message": msg})

        if options.get("dns_cache"):
            self._report(len(targets) + 1, total, "Flushing DNS cache...")
            success, msg = flush_dns_cache()
            results["actions"].append({"target": "dns_cache", "message": msg})

        if options.get("event_logs"):
            self._report(len(targets) + 1, total, "Clearing event logs...")
            self._clear_event_logs(results)

        results["total_freed_formatted"] = format_size(results["total_freed"])
        if self.db:
            self.db.log_cleanup("system_clean", "system", results["total_freed"])
        return results

    def _default_cleaning_options(self) -> Dict:
        return {
            "system_temp": True, "user_temp": True, "prefetch": False,
            "recycle_bin": True, "event_logs": False, "windows_update_cache": False,
            "delivery_optimization": False, "thumbnail_cache": True,
            "memory_dumps": True, "dns_cache": True,
        }

    def clean_app(self, app: Dict, actions: Dict = None) -> Dict:
        """Clean data for a specific application."""
        actions = actions or {
            "clear_cache": True, "clear_temp": True, "delete_logs": True,
            "delete_all_data": False, "kill_process": True,
        }
        results = {"total_freed": 0, "actions": [], "errors": []}
        name = app.get("name", "Unknown")

        if actions.get("kill_process"):
            from utils.process_utils import kill_process
            killed, errors = kill_process(name)
            results["actions"].append({"action": "kill_process", "killed": killed})
            results["errors"].extend(errors)

        folders_to_clean = []
        if actions.get("clear_cache"):
            folders_to_clean.extend(app.get("data_folders", []))
        if actions.get("clear_temp"):
            for folder in app.get("associated_folders", []):
                for sub in ["Temp", "temp", "Cache", "cache", "tmp"]:
                    temp_path = os.path.join(folder, sub)
                    if os.path.isdir(temp_path):
                        folders_to_clean.append(temp_path)
        if actions.get("delete_logs"):
            for folder in app.get("associated_folders", []):
                for sub in ["Logs", "logs", "log"]:
                    log_path = os.path.join(folder, sub)
                    if os.path.isdir(log_path):
                        folders_to_clean.append(log_path)
        if actions.get("delete_all_data"):
            folders_to_clean.extend(app.get("associated_folders", []))
            folders_to_clean.extend(app.get("data_folders", []))

        if self.config:
            app_config = self.config.get_app_config(name)
            folders_to_clean.extend(app_config.get("folders_to_clean", []))
            exclude = app_config.get("exclude_folders", [])
            folders_to_clean = [f for f in folders_to_clean if f not in exclude]

        protected = self.config.get("safety.protected_folders", []) if self.config else []
        total = len(folders_to_clean)

        for i, folder in enumerate(folders_to_clean):
            if not os.path.isdir(folder):
                continue
            if is_protected_path(folder, protected):
                results["errors"].append(f"Protected: {folder}")
                continue
            self._report(i, total, f"Cleaning {folder}...")
            freed, errors = self._clean_directory(folder)
            results["total_freed"] += freed
            results["actions"].append({"folder": folder, "freed": freed})
            results["errors"].extend(errors)

        results["total_freed_formatted"] = format_size(results["total_freed"])
        if self.db:
            self.db.log_cleanup("app_clean", name, results["total_freed"])
        return results

    def _clean_directory(self, path: str) -> Tuple[int, List[str]]:
        freed = 0
        errors = []
        try:
            for item in os.scandir(path):
                try:
                    if item.is_file(follow_symlinks=False):
                        size = item.stat().st_size
                        success, msg = safe_delete(item.path, use_recycle=True)
                        if success:
                            freed += size
                            if self.db:
                                self.db.log_deleted_file(item.path, size)
                        else:
                            errors.append(f"{item.path}: {msg}")
                    elif item.is_dir(follow_symlinks=False):
                        size = get_folder_size(item.path)
                        success, msg = safe_delete(item.path, use_recycle=True)
                        if success:
                            freed += size
                        else:
                            errors.append(f"{item.path}: {msg}")
                except (OSError, PermissionError) as e:
                    errors.append(str(e))
        except (OSError, PermissionError) as e:
            errors.append(str(e))
        return freed, errors

    def _clear_event_logs(self, results: Dict) -> None:
        logs = ["Application", "System", "Security"]
        for log in logs:
            try:
                subprocess.run(
                    ["wevtutil", "cl", log],
                    capture_output=True, timeout=30,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                results["actions"].append({"target": f"event_log_{log}", "status": "cleared"})
            except Exception as e:
                results["errors"].append(f"Event log {log}: {e}")

    def analyze_junk(self) -> Dict:
        """Analyze total junk on the system."""
        junk = {"total_size": 0, "categories": {}}

        for name, path_fn in self.SYSTEM_TARGETS.items():
            path = path_fn()
            if path and os.path.isdir(path):
                size = get_folder_size(path)
                junk["categories"][name] = {"path": path, "size": size, "formatted": format_size(size)}
                junk["total_size"] += size

        return junk

    def find_broken_shortcuts(self, search_path: str = None) -> List[str]:
        """Find broken shortcuts."""
        import win32com.client
        broken = []
        search_path = search_path or os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
        shell = win32com.client.Dispatch("WScript.Shell")

        for lnk in Path(search_path).rglob("*.lnk"):
            try:
                shortcut = shell.CreateShortCut(str(lnk))
                if shortcut.Targetpath and not os.path.exists(shortcut.Targetpath):
                    broken.append(str(lnk))
            except Exception:
                broken.append(str(lnk))
        return broken

    def clean_empty_folders(self, path: str) -> Tuple[int, List[str]]:
        from utils.file_utils import find_empty_folders
        empty = find_empty_folders(path)
        removed = 0
        errors = []
        for folder in empty:
            success, msg = safe_delete(folder, use_recycle=False)
            if success:
                removed += 1
            else:
                errors.append(msg)
        return removed, errors
