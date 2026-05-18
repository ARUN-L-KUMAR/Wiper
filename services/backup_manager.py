"""Backup and restore manager."""

import os
import shutil
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional


class BackupManager:
    """Manages app data backups and restoration."""

    def __init__(self, backup_dir: str = None):
        self.backup_dir = backup_dir or os.path.join(
            os.environ.get("USERPROFILE", ""), "PCOptimizerBackups"
        )
        Path(self.backup_dir).mkdir(parents=True, exist_ok=True)
        self._manifest_path = os.path.join(self.backup_dir, "manifest.json")
        self._manifest = self._load_manifest()

    def _load_manifest(self) -> dict:
        if os.path.exists(self._manifest_path):
            try:
                with open(self._manifest_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return {"backups": []}

    def _save_manifest(self) -> None:
        with open(self._manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._manifest, f, indent=2)

    def backup_app(self, app_name: str, folders: List[str]) -> Tuple[bool, str]:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{app_name}_{timestamp}"
        backup_path = os.path.join(self.backup_dir, backup_name)
        os.makedirs(backup_path, exist_ok=True)

        backed_up = []
        total_size = 0
        for folder in folders:
            if os.path.isdir(folder):
                dest = os.path.join(backup_path, os.path.basename(folder))
                try:
                    shutil.copytree(folder, dest)
                    backed_up.append({"source": folder, "dest": dest})
                    total_size += sum(
                        os.path.getsize(os.path.join(dp, f))
                        for dp, _, files in os.walk(dest)
                        for f in files
                    )
                except (OSError, shutil.Error) as e:
                    return False, str(e)

        entry = {
            "id": backup_name,
            "app_name": app_name,
            "timestamp": timestamp,
            "path": backup_path,
            "folders": backed_up,
            "size_bytes": total_size,
        }
        self._manifest["backups"].append(entry)
        self._save_manifest()
        return True, backup_path

    def restore_app(self, backup_id: str, target_paths: Dict[str, str] = None) -> Tuple[bool, str]:
        entry = next((b for b in self._manifest["backups"] if b["id"] == backup_id), None)
        if not entry:
            return False, "Backup not found"

        restored = 0
        for folder_info in entry["folders"]:
            source = folder_info["dest"]
            target = target_paths.get(folder_info["source"], folder_info["source"]) if target_paths else folder_info["source"]
            try:
                if os.path.exists(target):
                    shutil.rmtree(target)
                shutil.copytree(source, target)
                restored += 1
            except (OSError, shutil.Error) as e:
                return False, str(e)

        return True, f"Restored {restored} folders"

    def list_backups(self, app_name: str = None) -> List[Dict]:
        backups = self._manifest.get("backups", [])
        if app_name:
            backups = [b for b in backups if b["app_name"].lower() == app_name.lower()]
        return sorted(backups, key=lambda b: b["timestamp"], reverse=True)

    def delete_backup(self, backup_id: str) -> bool:
        entry = next((b for b in self._manifest["backups"] if b["id"] == backup_id), None)
        if not entry:
            return False
        try:
            shutil.rmtree(entry["path"], ignore_errors=True)
            self._manifest["backups"] = [b for b in self._manifest["backups"] if b["id"] != backup_id]
            self._save_manifest()
            return True
        except OSError:
            return False
