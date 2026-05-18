"""Safety manager for protected operations."""

import os
import subprocess
from typing import Dict, List, Tuple, Optional
from datetime import datetime

from utils.process_utils import is_admin
from utils.file_utils import is_protected_path, backup_folder


class SafetyManager:
    """Ensures safe operations with backups, restore points, and confirmations."""

    CRITICAL_PATHS = [
        "C:\\Windows", "C:\\Windows\\System32", "C:\\Windows\\SysWOW64",
        "C:\\Program Files", "C:\\Program Files (x86)",
        "C:\\Users\\Default", "C:\\Boot", "C:\\Recovery",
    ]

    CRITICAL_PROCESSES = [
        "csrss", "winlogon", "services", "lsass", "smss", "system",
        "svchost", "explorer", "dwm", "wininit",
    ]

    def __init__(self, config=None, db=None):
        self.config = config
        self.db = db
        self._whitelist: List[str] = []
        if config:
            self._whitelist = config.get("safety.protected_apps", [])

    @property
    def is_admin(self) -> bool:
        return is_admin()

    @property
    def safe_delete_enabled(self) -> bool:
        return self.config.get("safety.safe_delete_mode", True) if self.config else True

    @property
    def backup_enabled(self) -> bool:
        return self.config.get("safety.backup_before_delete", True) if self.config else True

    @property
    def restore_point_enabled(self) -> bool:
        return self.config.get("safety.create_restore_point", True) if self.config else True

    def validate_path(self, path: str) -> Tuple[bool, str]:
        """Validate if a path is safe to modify."""
        if not path or not os.path.exists(path):
            return False, "Path does not exist"

        norm = os.path.normpath(path)
        protected = self.CRITICAL_PATHS
        if self.config:
            protected = self.config.get("safety.protected_folders", protected)

        if is_protected_path(norm, protected):
            return False, f"Protected system path: {path}"

        return True, "OK"

    def validate_app_operation(self, app_name: str, operation: str) -> Tuple[bool, str]:
        """Validate if an app operation is safe."""
        name_lower = app_name.lower()
        protected = self._whitelist + self.CRITICAL_PROCESSES

        for p in protected:
            if p.lower() in name_lower:
                return False, f"Protected application: {app_name}"

        return True, "OK"

    def create_restore_point(self, description: str = "PC Optimizer Pro Cleanup") -> Tuple[bool, str]:
        """Create a Windows restore point."""
        if not self.restore_point_enabled:
            return True, "Restore points disabled"

        if not self.is_admin:
            return False, "Administrator privileges required for restore points"

        try:
            ps_script = f'''
            Checkpoint-Computer -Description "{description}" -RestorePointType "MODIFY_SETTINGS"
            '''
            result = subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True, text=True, timeout=120,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if result.returncode == 0:
                if self.db:
                    self.db.log_cleanup("restore_point", description, 0, "success")
                return True, "Restore point created"
            return False, result.stderr or "Failed to create restore point"
        except Exception as e:
            return False, str(e)

    def backup_before_operation(self, paths: List[str], backup_dir: str = None) -> Tuple[bool, str, List[str]]:
        """Backup folders before deletion."""
        if not self.backup_enabled:
            return True, "Backup disabled", []

        backup_dir = backup_dir or os.path.join(
            os.environ.get("USERPROFILE", ""), "PCOptimizerBackups"
        )
        os.makedirs(backup_dir, exist_ok=True)
        backed_up = []

        for path in paths:
            if os.path.isdir(path):
                success, result = backup_folder(path, backup_dir)
                if success:
                    backed_up.append(result)
                else:
                    return False, f"Backup failed for {path}: {result}", backed_up

        return True, f"Backed up {len(backed_up)} items", backed_up

    def get_confirmation_message(self, operation: str, target: str, size: int = 0) -> str:
        from utils.file_utils import format_size
        size_str = format_size(size) if size else "unknown size"
        return (
            f"Are you sure you want to {operation}?\n\n"
            f"Target: {target}\n"
            f"Estimated size: {size_str}\n\n"
            f"This action may not be easily reversible."
        )

    def add_to_whitelist(self, app_name: str) -> None:
        if app_name not in self._whitelist:
            self._whitelist.append(app_name)
            if self.config:
                self.config.set("safety.protected_apps", self._whitelist)

    def remove_from_whitelist(self, app_name: str) -> None:
        if app_name in self._whitelist:
            self._whitelist.remove(app_name)
            if self.config:
                self.config.set("safety.protected_apps", self._whitelist)

    def get_safety_report(self) -> Dict:
        return {
            "is_admin": self.is_admin,
            "safe_delete": self.safe_delete_enabled,
            "backup_enabled": self.backup_enabled,
            "restore_points": self.restore_point_enabled,
            "protected_apps_count": len(self._whitelist),
            "protected_folders_count": len(
                self.config.get("safety.protected_folders", []) if self.config else self.CRITICAL_PATHS
            ),
        }
