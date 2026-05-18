"""RAM optimization service."""

import ctypes
import psutil
from typing import Dict, List, Tuple, Optional, Callable

from utils.process_utils import get_running_processes, set_process_priority, kill_process


class RAMOptimizer:
    """Memory optimization using Windows APIs and process management."""

    PROTECTED_PROCESSES = {
        "system", "registry", "smss.exe", "csrss.exe", "wininit.exe",
        "services.exe", "lsass.exe", "svchost.exe", "explorer.exe",
        "dwm.exe", "winlogon.exe", "python.exe", "pythonw.exe",
    }

    IDLE_PROCESS_NAMES = {
        "yourphone.exe", "gamebar.exe", "gamebarpresencewriter.exe",
        "searchapp.exe", "runtimebroker.exe", "shellexperiencehost.exe",
        "startmenuexperiencehost.exe", "textinputhost.exe",
    }

    def __init__(self, config=None, db=None):
        self.config = config
        self.db = db
        self._before_stats: Optional[Dict] = None

    def get_memory_stats(self) -> Dict:
        mem = psutil.virtual_memory()
        return {
            "total_mb": round(mem.total / (1024 ** 2), 1),
            "used_mb": round(mem.used / (1024 ** 2), 1),
            "available_mb": round(mem.available / (1024 ** 2), 1),
            "percent": mem.percent,
            "free_mb": round(mem.free / (1024 ** 2), 1),
        }

    def optimize(self, options: Dict = None) -> Dict:
        """Run RAM optimization."""
        options = options or {
            "cleanup_memory": True,
            "kill_idle": False,
            "compress_memory": True,
            "adjust_priorities": False,
        }

        if self.config:
            options["kill_idle"] = self.config.get("ram.kill_idle_processes", options["kill_idle"])
            options["compress_memory"] = self.config.get("ram.compress_memory", options["compress_memory"])
            options["adjust_priorities"] = self.config.get("ram.adjust_priorities", options["adjust_priorities"])

        self._before_stats = self.get_memory_stats()
        results = {"actions": [], "processes_killed": 0, "memory_freed_mb": 0}

        if options.get("cleanup_memory"):
            freed = self._empty_working_sets()
            results["actions"].append({"action": "empty_working_sets", "result": freed})
            results["memory_freed_mb"] += freed

        if options.get("kill_idle"):
            killed = self._kill_idle_processes()
            results["processes_killed"] = killed
            results["actions"].append({"action": "kill_idle", "count": killed})

        if options.get("compress_memory"):
            compressed = self._compress_memory()
            results["actions"].append({"action": "compress_memory", "success": compressed})

        if options.get("adjust_priorities"):
            adjusted = self._adjust_background_priorities()
            results["actions"].append({"action": "adjust_priorities", "count": adjusted})

        after_stats = self.get_memory_stats()
        results["before"] = self._before_stats
        results["after"] = after_stats
        results["memory_freed_mb"] = max(0, after_stats["available_mb"] - self._before_stats["available_mb"])

        if self.db:
            self.db.log_cleanup("ram_optimize", "system", int(results["memory_freed_mb"] * 1024 * 1024))
        return results

    def _empty_working_sets(self) -> float:
        """Empty working sets of processes to free RAM."""
        freed_before = psutil.virtual_memory().used
        try:
            kernel32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi

            EmptyWorkingSet = psapi.EmptyWorkingSet
            processes = psutil.process_iter(["pid", "name"])

            for proc in processes:
                try:
                    name = proc.info["name"].lower()
                    if name in self.PROTECTED_PROCESSES:
                        continue
                    handle = kernel32.OpenProcess(0x001F0FFF, False, proc.info["pid"])
                    if handle:
                        EmptyWorkingSet(handle)
                        kernel32.CloseHandle(handle)
                except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                    continue
        except Exception:
            pass

        freed_after = psutil.virtual_memory().used
        return round(max(0, (freed_before - freed_after) / (1024 ** 2)), 1)

    def _kill_idle_processes(self) -> int:
        killed = 0
        for proc in psutil.process_iter(["pid", "name", "status"]):
            try:
                name = proc.info["name"].lower()
                if name in self.PROTECTED_PROCESSES:
                    continue
                if name in self.IDLE_PROCESS_NAMES or proc.info.get("status") == psutil.STATUS_IDLE:
                    proc.terminate()
                    proc.wait(timeout=3)
                    killed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
                continue
        return killed

    def _compress_memory(self) -> bool:
        """Attempt memory compression via Windows API."""
        try:
            kernel32 = ctypes.windll.kernel32
            result = kernel32.SetProcessWorkingSetSize(-1, -1, -1)
            return bool(result)
        except Exception:
            return False

    def _adjust_background_priorities(self) -> int:
        adjusted = 0
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                name = proc.info["name"].lower()
                if name in self.PROTECTED_PROCESSES:
                    continue
                if name in self.IDLE_PROCESS_NAMES:
                    if set_process_priority(proc.info["pid"], "below_normal"):
                        adjusted += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return adjusted

    def get_top_memory_processes(self, limit: int = 10) -> List[Dict]:
        processes = get_running_processes()
        return sorted(processes, key=lambda p: p["memory_mb"], reverse=True)[:limit]

    def should_auto_optimize(self) -> bool:
        if not self.config:
            return False
        threshold = self.config.get("ram.auto_optimize_threshold_mb", 4096)
        stats = self.get_memory_stats()
        return stats["available_mb"] < threshold
