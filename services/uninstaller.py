"""Application uninstall and reinstall service."""

import os
import subprocess
import shutil
from typing import Dict, List, Tuple, Optional

from utils.registry_utils import find_app_registry_entries
from utils.file_utils import safe_delete, get_folder_size, format_size
from utils.process_utils import kill_process


class UninstallerService:
    """Handles application uninstallation and reinstallation."""

    def __init__(self, config=None, db=None, safety=None, cleaning_engine=None):
        self.config = config
        self.db = db
        self.safety = safety
        self.cleaning_engine = cleaning_engine

    def uninstall(self, app: Dict, silent: bool = True, clean_residuals: bool = True) -> Dict:
        """Uninstall an application."""
        results = {"status": "pending", "steps": [], "errors": []}
        name = app.get("name", "Unknown")

        if self.safety:
            valid, msg = self.safety.validate_app_operation(name, "uninstall")
            if not valid:
                return {"status": "blocked", "error": msg}

        if self.safety and self.safety.restore_point_enabled:
            success, msg = self.safety.create_restore_point(f"Before uninstalling {name}")
            results["steps"].append({"step": "restore_point", "success": success, "message": msg})

        killed, errors = kill_process(name, force=True)
        results["steps"].append({"step": "kill_process", "killed": killed})

        uninstall_str = app.get("quiet_uninstall_string") or app.get("uninstall_string", "")
        if uninstall_str:
            success, msg = self._run_uninstaller(uninstall_str, silent)
            results["steps"].append({"step": "uninstall", "success": success, "message": msg})
            if not success:
                results["errors"].append(msg)
        else:
            results["steps"].append({"step": "uninstall", "success": False, "message": "No uninstaller found"})

        if clean_residuals:
            residual = self.clean_residuals(app)
            results["steps"].append({"step": "clean_residuals", **residual})

        results["status"] = "success" if not results["errors"] else "partial"
        if self.db:
            self.db.log_cleanup("uninstall", name, 0, results["status"])
        return results

    def _run_uninstaller(self, uninstall_str: str, silent: bool) -> Tuple[bool, str]:
        try:
            cmd = uninstall_str
            if silent:
                if ".msi" in cmd.lower():
                    if "msiexec" not in cmd.lower():
                        cmd = f'msiexec /x {cmd} /quiet /norestart'
                    elif "/quiet" not in cmd.lower():
                        cmd += " /quiet /norestart"
                elif ".exe" in cmd.lower() and "/S" not in cmd and "/silent" not in cmd.lower():
                    cmd += " /S"

            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=300,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return result.returncode == 0, result.stdout or result.stderr or "Completed"
        except subprocess.TimeoutExpired:
            return False, "Uninstaller timed out"
        except Exception as e:
            return False, str(e)

    def clean_residuals(self, app: Dict) -> Dict:
        """Clean leftover files and registry entries after uninstall."""
        results = {"freed": 0, "folders_removed": 0, "registry_cleaned": 0, "errors": []}
        name = app.get("name", "")

        folders = app.get("associated_folders", []) + app.get("data_folders", [])
        install_loc = app.get("install_location", "")
        if install_loc and install_loc not in folders:
            folders.append(install_loc)

        for folder in folders:
            if os.path.isdir(folder):
                if self.safety:
                    valid, msg = self.safety.validate_path(folder)
                    if not valid:
                        results["errors"].append(msg)
                        continue
                size = get_folder_size(folder)
                success, msg = safe_delete(folder)
                if success:
                    results["freed"] += size
                    results["folders_removed"] += 1
                else:
                    results["errors"].append(f"{folder}: {msg}")

        registry_entries = find_app_registry_entries(name)
        for entry in registry_entries:
            try:
                import winreg
                from utils.registry_utils import delete_registry_key
                if delete_registry_key(entry["hive"], entry["path"]):
                    results["registry_cleaned"] += 1
            except Exception as e:
                results["errors"].append(str(e))

        results["freed_formatted"] = format_size(results["freed"])
        return results

    def reinstall(self, app: Dict, installer_path: str = None) -> Dict:
        """Reinstall an application."""
        results = {"status": "pending", "steps": [], "errors": []}
        name = app.get("name", "")

        uninstall_result = self.uninstall(app, silent=True, clean_residuals=True)
        results["steps"].append({"step": "uninstall_for_reinstall", **uninstall_result})

        source = installer_path or ""
        if self.config:
            app_config = self.config.get_app_config(name)
            source = source or app_config.get("reinstall_source", "")

        if not source:
            winget_result = self._reinstall_via_winget(name)
            if winget_result["success"]:
                results["steps"].append({"step": "reinstall_winget", **winget_result})
                results["status"] = "success"
                return results
            results["errors"].append("No reinstall source specified and winget failed")
            results["status"] = "failed"
            return results

        success, msg = self._run_installer(source)
        results["steps"].append({"step": "reinstall", "success": success, "message": msg})
        results["status"] = "success" if success else "failed"

        if self.db:
            self.db.log_cleanup("reinstall", name, 0, results["status"])
        return results

    def _run_installer(self, path: str) -> Tuple[bool, str]:
        if not os.path.exists(path):
            return False, f"Installer not found: {path}"

        try:
            if path.lower().endswith(".msi"):
                cmd = f'msiexec /i "{path}" /quiet /norestart'
            else:
                cmd = f'"{path}" /S'

            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=600,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return result.returncode == 0, "Installation completed"
        except Exception as e:
            return False, str(e)

    def _reinstall_via_winget(self, app_name: str) -> Dict:
        try:
            result = subprocess.run(
                ["winget", "install", app_name, "--accept-package-agreements", "--accept-source-agreements"],
                capture_output=True, text=True, timeout=300,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return {"success": result.returncode == 0, "message": result.stdout or result.stderr}
        except Exception as e:
            return {"success": False, "message": str(e)}

    def uninstall_via_winget(self, app_name: str) -> Dict:
        try:
            result = subprocess.run(
                ["winget", "uninstall", app_name, "--accept-source-agreements"],
                capture_output=True, text=True, timeout=300,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return {"success": result.returncode == 0, "message": result.stdout or result.stderr}
        except Exception as e:
            return {"success": False, "message": str(e)}

    def uninstall_via_choco(self, app_name: str) -> Dict:
        try:
            result = subprocess.run(
                ["choco", "uninstall", app_name, "-y"],
                capture_output=True, text=True, timeout=300,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return {"success": result.returncode == 0, "message": result.stdout or result.stderr}
        except Exception as e:
            return {"success": False, "message": str(e)}
