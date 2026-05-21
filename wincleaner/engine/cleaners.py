"""Low-level cleaning operations for folders and system actions."""

import ctypes
import json
import os
import shutil
import subprocess
from typing import List, Tuple

from .constants import BACKUP_DIR, BACKUP_ENABLED
from .utils import file_size, folder_size


def remove_folder_contents(path: str) -> Tuple[int, str]:
    """Delete everything inside path, keep the folder itself."""
    freed = 0
    errors: List[str] = []
    if not os.path.isdir(path):
        return 0, ""

    try:
        if BACKUP_ENABLED and os.path.isdir(path):
            try:
                import datetime as _dt
                bname = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                dest = os.path.join(BACKUP_DIR, bname, os.path.basename(path))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copytree(path, dest)
                try:
                    mf = os.path.join(BACKUP_DIR, bname, "manifest.json")
                    manifest = {dest: path}
                    with open(mf, "w", encoding="utf-8") as _fh:
                        json.dump(manifest, _fh)
                except Exception:
                    pass
            except Exception:
                pass
    except Exception:
        pass

    for item in os.listdir(path):
        p = os.path.join(path, item)
        try:
            if os.path.isfile(p) or os.path.islink(p):
                freed += file_size(p)
                os.remove(p)
            elif os.path.isdir(p):
                freed += folder_size(p)
                shutil.rmtree(p, ignore_errors=True)
        except Exception as exc:
            errors.append(str(exc))
    return freed, ("; ".join(errors[:3]) if errors else "")


def remove_path(path: str) -> Tuple[int, str]:
    """Delete a file or folder path entirely."""
    if not os.path.exists(path):
        return 0, ""
    try:
        if os.path.isdir(path):
            freed = folder_size(path)
            if BACKUP_ENABLED:
                try:
                    import datetime as _dt
                    bname = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                    dest = os.path.join(BACKUP_DIR, bname, os.path.basename(path))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    shutil.copytree(path, dest)
                    try:
                        mf = os.path.join(BACKUP_DIR, bname, "manifest.json")
                        manifest = {dest: path}
                        with open(mf, "w", encoding="utf-8") as _fh:
                            json.dump(manifest, _fh)
                    except Exception:
                        pass
                except Exception:
                    pass
            shutil.rmtree(path, ignore_errors=True)
            return freed, ""
        if os.path.isfile(path) or os.path.islink(path):
            freed = file_size(path)
            os.remove(path)
            return freed, ""
    except Exception as exc:
        return 0, str(exc)
    return 0, ""


def clean_recycle_bin() -> Tuple[int, str]:
    try:
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x0007)
        return 0, ""
    except Exception as exc:
        return 0, str(exc)


def clear_event_logs() -> Tuple[int, str]:
    logs = [
        "Application", "System", "Security", "Setup",
        "Microsoft-Windows-WindowsUpdateClient/Operational",
        "Microsoft-Windows-Defender/Operational",
    ]
    errors: List[str] = []
    for log in logs:
        try:
            r = subprocess.run(["wevtutil", "cl", log],
                               capture_output=True, timeout=30)
            if r.returncode not in (0, 5):
                errors.append(f"{log}:exit{r.returncode}")
        except Exception as exc:
            errors.append(f"{log}:{exc}")
    return 0, ("; ".join(errors) if errors else "")


def flush_dns() -> Tuple[int, str]:
    try:
        subprocess.run(["ipconfig", "/flushdns"],
                       capture_output=True, timeout=15, check=True)
        return 0, ""
    except Exception as exc:
        return 0, str(exc)


def optimize_ram() -> Tuple[int, str]:
    try:
        import psutil
        for proc in psutil.process_iter(["pid"]):
            try:
                h = ctypes.windll.kernel32.OpenProcess(
                    0x1F0FFF, False, proc.info["pid"])
                if h:
                    ctypes.windll.psapi.EmptyWorkingSet(h)
                    ctypes.windll.kernel32.CloseHandle(h)
            except Exception:
                pass
        return 0, ""
    except ImportError:
        pass
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "[System.GC]::Collect();"
             "[System.GC]::WaitForPendingFinalizers();"
             "[System.GC]::Collect()"],
            capture_output=True, timeout=20)
        return 0, ""
    except Exception as exc:
        return 0, str(exc)


def dism_cleanup() -> Tuple[int, str]:
    try:
        r = subprocess.run(
            ["dism", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
            capture_output=True, text=True, timeout=600)
        return 0, ("" if r.returncode == 0 else r.stderr.strip()[:300])
    except Exception as exc:
        return 0, str(exc)


def firefox_cache_clean(profiles_dir: str) -> Tuple[int, str]:
    freed = 0
    errors: List[str] = []
    try:
        for profile in os.listdir(profiles_dir):
            pp = os.path.join(profiles_dir, profile)
            if not os.path.isdir(pp):
                continue
            for sub in ("cache2", "startupCache", "thumbnails",
                        "shader-cache", "OfflineCache"):
                p = os.path.join(pp, sub)
                if os.path.isdir(p):
                    sz, err = remove_folder_contents(p)
                    freed += sz
                    if err:
                        errors.append(err)
    except Exception as exc:
        errors.append(str(exc))
    return freed, ("; ".join(errors[:2]) if errors else "")
