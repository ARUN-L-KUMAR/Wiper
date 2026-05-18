"""Automation engine for scheduled and trigger-based cleanup."""

import json
import os
import time
import threading
from pathlib import Path
from typing import Dict, List, Optional, Callable
from datetime import datetime

import schedule


class AutomationEngine:
    """Manages automation profiles, triggers, and scheduled tasks."""

    def __init__(self, config=None, db=None, cleaning_engine=None,
                 ram_optimizer=None, browser_cleaner=None, app_detector=None):
        self.config = config
        self.db = db
        self.cleaning_engine = cleaning_engine
        self.ram_optimizer = ram_optimizer
        self.browser_cleaner = browser_cleaner
        self.app_detector = app_detector

        self.profiles_dir = Path(__file__).parent.parent / "profiles"
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self._profiles: Dict[str, dict] = {}
        self._running = False
        self._scheduler_thread: Optional[threading.Thread] = None
        self._watchdog_thread: Optional[threading.Thread] = None
        self._progress_callback: Optional[Callable] = None
        self._load_profiles()

    def set_progress_callback(self, callback: Callable) -> None:
        self._progress_callback = callback

    def _report(self, message: str, progress: int = 0) -> None:
        if self._progress_callback:
            self._progress_callback(progress, message)

    def _load_profiles(self) -> None:
        self._profiles.clear()
        for file in self.profiles_dir.glob("*.json"):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                name = profile.get("profile_name", file.stem)
                self._profiles[name] = profile
            except (json.JSONDecodeError, OSError):
                continue

    def list_profiles(self) -> List[Dict]:
        return [
            {"name": name, "apps": p.get("apps", []), "actions": p.get("actions", {})}
            for name, p in self._profiles.items()
        ]

    def get_profile(self, name: str) -> Optional[Dict]:
        return self._profiles.get(name)

    def save_profile(self, profile: Dict) -> bool:
        name = profile.get("profile_name", "unnamed")
        path = self.profiles_dir / f"{name.replace(' ', '_').lower()}.json"
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(profile, f, indent=2)
            self._profiles[name] = profile
            return True
        except OSError:
            return False

    def delete_profile(self, name: str) -> bool:
        if name in self._profiles:
            del self._profiles[name]
            for file in self.profiles_dir.glob("*.json"):
                try:
                    with open(file, "r", encoding="utf-8") as f:
                        p = json.load(f)
                    if p.get("profile_name") == name:
                        file.unlink()
                        return True
                except (json.JSONDecodeError, OSError):
                    continue
        return False

    def import_profile(self, path: str) -> bool:
        try:
            with open(path, "r", encoding="utf-8") as f:
                profile = json.load(f)
            return self.save_profile(profile)
        except (json.JSONDecodeError, OSError):
            return False

    def export_profile(self, name: str, path: str) -> bool:
        profile = self._profiles.get(name)
        if not profile:
            return False
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(profile, f, indent=2)
            return True
        except OSError:
            return False

    def run_profile(self, name: str) -> Dict:
        """Execute an automation profile."""
        profile = self._profiles.get(name)
        if not profile:
            return {"status": "error", "message": f"Profile not found: {name}"}

        results = {
            "profile": name,
            "status": "running",
            "started_at": datetime.now().isoformat(),
            "steps": [],
            "total_freed": 0,
        }

        rules = profile.get("custom_rules", {})
        actions = profile.get("actions", {})
        apps = profile.get("apps", [])

        if rules.get("backup_before_delete") and self.cleaning_engine:
            self._report("Creating backup...", 5)

        pre_actions = profile.get("pre_actions", [])
        for action in pre_actions:
            self._report(f"Pre-action: {action.get('type', 'unknown')}", 10)
            result = self._execute_action(action)
            results["steps"].append({"phase": "pre", **result})

        delay = profile.get("delay_seconds", 0)
        if delay:
            time.sleep(delay)

        if actions.get("clear_cache") or actions.get("delete_logs"):
            progress_base = 20
            for i, app_name in enumerate(apps):
                self._report(f"Cleaning {app_name}...", progress_base + int(40 * i / max(len(apps), 1)))
                app = self.app_detector.get_app(app_name) if self.app_detector else None
                if app:
                    if rules.get("skip_if_running") and app.get("is_running"):
                        results["steps"].append({"app": app_name, "status": "skipped", "reason": "running"})
                        continue
                    clean_result = self.cleaning_engine.clean_app(app, actions)
                    results["steps"].append({"app": app_name, **clean_result})
                    results["total_freed"] += clean_result.get("total_freed", 0)

        if actions.get("optimize_ram") and self.ram_optimizer:
            self._report("Optimizing RAM...", 65)
            ram_result = self.ram_optimizer.optimize()
            results["steps"].append({"action": "ram_optimize", **ram_result})

        if actions.get("browser_cleanup") and self.browser_cleaner:
            self._report("Cleaning browsers...", 75)
            browser_result = self.browser_cleaner.clean_all_browsers()
            results["steps"].append({"action": "browser_cleanup", **browser_result})
            results["total_freed"] += browser_result.get("total_freed", 0)

        if actions.get("system_cleanup") and self.cleaning_engine:
            self._report("System cleanup...", 85)
            sys_result = self.cleaning_engine.clean_system()
            results["steps"].append({"action": "system_cleanup", **sys_result})
            results["total_freed"] += sys_result.get("total_freed", 0)

        post_actions = profile.get("post_actions", [])
        for action in post_actions:
            self._report(f"Post-action: {action.get('type', 'unknown')}", 95)
            result = self._execute_action(action)
            results["steps"].append({"phase": "post", **result})

        results["status"] = "success"
        results["completed_at"] = datetime.now().isoformat()

        if self.db:
            self.db.log_automation(name, "success", len(results["steps"]), results["total_freed"])

        self._report("Profile completed!", 100)
        return results

    def _execute_action(self, action: Dict) -> Dict:
        action_type = action.get("type", "")
        if action_type == "script":
            return self._run_script(action.get("path", ""))
        elif action_type == "delay":
            seconds = action.get("seconds", 1)
            time.sleep(seconds)
            return {"type": "delay", "seconds": seconds}
        elif action_type == "notification":
            return {"type": "notification", "message": action.get("message", "")}
        elif action_type == "condition":
            return self._evaluate_condition(action)
        return {"type": action_type, "status": "unknown"}

    def _run_script(self, script_path: str) -> Dict:
        if not os.path.exists(script_path):
            return {"type": "script", "status": "error", "message": "Script not found"}
        try:
            import subprocess
            result = subprocess.run(
                ["python", script_path], capture_output=True, text=True, timeout=120,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return {"type": "script", "status": "success" if result.returncode == 0 else "error",
                    "output": result.stdout[:500]}
        except Exception as e:
            return {"type": "script", "status": "error", "message": str(e)}

    def _evaluate_condition(self, action: Dict) -> Dict:
        condition = action.get("condition", {})
        field = condition.get("field", "")
        operator = condition.get("operator", ">")
        value = condition.get("value", 0)
        then_profile = condition.get("then_profile", "")

        current_value = self._get_condition_value(field)
        met = self._compare(current_value, operator, value)

        result = {"type": "condition", "field": field, "met": met, "current": current_value}
        if met and then_profile:
            sub_result = self.run_profile(then_profile)
            result["triggered_profile"] = then_profile
            result["sub_result"] = sub_result
        return result

    def _get_condition_value(self, field: str) -> float:
        if field == "junk_size_gb" and self.cleaning_engine:
            junk = self.cleaning_engine.analyze_junk()
            return junk.get("total_size", 0) / (1024 ** 3)
        elif field == "ram_available_mb" and self.ram_optimizer:
            return self.ram_optimizer.get_memory_stats().get("available_mb", 0)
        elif field == "disk_free_gb":
            import psutil
            return psutil.disk_usage("C:\\").free / (1024 ** 3)
        return 0

    def _compare(self, current: float, operator: str, value: float) -> bool:
        ops = {">": lambda a, b: a > b, "<": lambda a, b: a < b,
               ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b,
               "==": lambda a, b: a == b}
        return ops.get(operator, lambda a, b: False)(current, value)

    def schedule_profile(self, name: str, schedule_str: str) -> bool:
        """Schedule a profile. Format: 'daily HH:MM', 'hourly', 'every N minutes'."""
        try:
            parts = schedule_str.lower().split()
            if parts[0] == "daily" and len(parts) >= 2:
                schedule.every().day.at(parts[1]).do(self.run_profile, name)
            elif parts[0] == "hourly":
                schedule.every().hour.do(self.run_profile, name)
            elif parts[0] == "every" and len(parts) >= 3:
                n = int(parts[1])
                unit = parts[2]
                if "minute" in unit:
                    schedule.every(n).minutes.do(self.run_profile, name)
                elif "hour" in unit:
                    schedule.every(n).hours.do(self.run_profile, name)
            return True
        except Exception:
            return False

    def start_scheduler(self) -> None:
        if self._running:
            return
        self._running = True
        self._scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()

    def stop_scheduler(self) -> None:
        self._running = False

    def _scheduler_loop(self) -> None:
        while self._running:
            schedule.run_pending()
            time.sleep(30)

    def start_watchdog(self, interval_seconds: int = 300) -> None:
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            return
        self._watchdog_thread = threading.Thread(
            target=self._watchdog_loop, args=(interval_seconds,), daemon=True
        )
        self._watchdog_thread.start()

    def _watchdog_loop(self, interval: int) -> None:
        threshold = self.config.get("automation.junk_threshold_gb", 5.0) if self.config else 5.0
        default_profile = self.config.get("automation.default_profile", "default") if self.config else "default"

        while self._running:
            try:
                junk_gb = self._get_condition_value("junk_size_gb")
                if junk_gb > threshold:
                    self.run_profile(default_profile)
            except Exception:
                pass
            time.sleep(interval)
