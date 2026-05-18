"""Process management utilities."""

import psutil
import subprocess
import ctypes
from typing import List, Dict, Optional, Tuple


def is_admin() -> bool:
    """Check if running with administrator privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def request_admin() -> bool:
    """Re-launch with admin privileges."""
    try:
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "python", " ".join(__import__("sys").argv), None, 1
        )
        return True
    except Exception:
        return False


def get_running_processes() -> List[Dict]:
    """Get list of running processes (memory-focused; avoids per-process CPU sampling)."""
    processes = []
    for proc in psutil.process_iter(["pid", "name", "memory_info", "status"]):
        try:
            info = proc.info
            mem = info.get("memory_info")
            processes.append({
                "pid": info["pid"],
                "name": info["name"],
                "memory_mb": round(mem.rss / (1024 * 1024), 1) if mem else 0,
                "cpu_percent": 0.0,
                "status": info.get("status", "unknown"),
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return processes


def find_processes_by_name(name: str) -> List[psutil.Process]:
    """Find processes matching name."""
    matches = []
    name_lower = name.lower()
    for proc in psutil.process_iter(["name", "pid"]):
        try:
            if name_lower in proc.info["name"].lower():
                matches.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return matches


def kill_process(name: str, force: bool = False) -> Tuple[int, List[str]]:
    """Kill processes by name. Returns (count, errors)."""
    killed = 0
    errors = []
    for proc in find_processes_by_name(name):
        try:
            if force:
                proc.kill()
            else:
                proc.terminate()
            proc.wait(timeout=5)
            killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired) as e:
            errors.append(str(e))
    return killed, errors


def get_process_count() -> int:
    return len(psutil.pids())


def set_process_priority(pid: int, priority: str = "below_normal") -> bool:
    """Set process priority."""
    priority_map = {
        "idle": psutil.IDLE_PRIORITY_CLASS,
        "below_normal": psutil.BELOW_NORMAL_PRIORITY_CLASS,
        "normal": psutil.NORMAL_PRIORITY_CLASS,
        "above_normal": psutil.ABOVE_NORMAL_PRIORITY_CLASS,
        "high": psutil.HIGH_PRIORITY_CLASS,
    }
    try:
        proc = psutil.Process(pid)
        proc.nice(priority_map.get(priority, psutil.BELOW_NORMAL_PRIORITY_CLASS))
        return True
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False


def flush_dns_cache() -> Tuple[bool, str]:
    """Flush Windows DNS cache."""
    try:
        result = subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True, text=True, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return result.returncode == 0, result.stdout.strip()
    except Exception as e:
        return False, str(e)


def empty_recycle_bin() -> Tuple[bool, str]:
    """Empty the Windows recycle bin."""
    try:
        import win32com.shell.shell as shell
        import win32com.shell.shellcon as shellcon
        shell.SHEmptyRecycleBin(None, None, shellcon.SHERB_NOCONFIRMATION | shellcon.SHERB_NOPROGRESSUI)
        return True, "Recycle bin emptied"
    except Exception as e:
        try:
            result = subprocess.run(
                ["powershell", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
                capture_output=True, text=True, timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return True, "Recycle bin emptied"
        except Exception as e2:
            return False, str(e2)
