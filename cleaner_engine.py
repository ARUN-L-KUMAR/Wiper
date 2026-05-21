"""
cleaner_engine.py  —  Windows 11 System Cleaner  |  Core Engine
All cleaning logic, registry scanning, and config persistence live here.
Zero tkinter imports — pure logic only.

Requirements: Python 3.10+   (winreg, ctypes, shutil are built-in)
Optional:     pip install psutil   (for RAM optimisation)
"""

import os
import sys
import shutil
import winreg
import ctypes
import subprocess
import tempfile
import json
import datetime
from dataclasses import dataclass, field
from typing import Callable, List, Tuple, Optional

# ── Windows 11 standard environment paths ─────────────────────────────────────
APPDATA      = os.environ.get("APPDATA",      "")
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")
TEMP         = os.environ.get("TEMP",         tempfile.gettempdir())
USERPROFILE  = os.environ.get("USERPROFILE",  "")
WINDIR       = os.environ.get("WINDIR",       r"C:\Windows")
PROGRAMDATA  = os.environ.get("PROGRAMDATA",  r"C:\ProgramData")
SYSTEMDRIVE  = os.environ.get("SYSTEMDRIVE",  "C:")
CONFIG_PATH  = os.path.join(LOCALAPPDATA, "WinCleaner", "config.json")

# Quick-win backup configuration (can be enabled by UI at runtime)
BACKUP_ENABLED = False
BACKUP_DIR = os.path.join(LOCALAPPDATA, "WinCleaner", "backups")
# ── Data structures ───────────────────────────────────────────────────────────

@dataclass
class CleanTarget:
    """One cleanable item — either a file-system path or a named action."""
    label:      str
    path:       str   # absolute path; empty string for action-only targets
    kind:       str   # 'folder_contents' | 'firefox_cache' | 'action'
    size_bytes: int   = 0
    cleaned:    bool  = False
    error:      str   = ""

@dataclass
class AppEntry:
    """An installed application discovered from the Windows registry."""
    name:             str
    display_name:     str
    publisher:        str   = ""
    install_location: str   = ""
    uninstall_string: str   = ""
    quiet_uninstall:  str   = ""
    version:          str   = ""
    size_mb:          float = 0.0
    targets: List[CleanTarget] = field(default_factory=list)
    # flags set by the UI
    do_cache:       bool = True
    do_data:        bool = False
    do_uninstall:   bool = False
    do_reinstall:   bool = False
    reinstall_path: str  = ""

@dataclass
class CleanResult:
    label:       str
    success:     bool
    freed_bytes: int = 0
    error:       str = ""
    timestamp:   str = field(
        default_factory=lambda: datetime.datetime.now().strftime("%H:%M:%S"))

# ── Size helpers ──────────────────────────────────────────────────────────────

def folder_size(path: str) -> int:
    total = 0
    try:
        for dp, _, files in os.walk(path):
            for fn in files:
                try:
                    total += os.path.getsize(os.path.join(dp, fn))
                except OSError:
                    pass
    except OSError:
        pass
    return total

def file_size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0

def fmt_size(b) -> str:
    b = float(b)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} PB"

# ── Registry helpers ──────────────────────────────────────────────────────────

def _reg_str(key, name: str, default: str = "") -> str:
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return str(val).strip()
    except OSError:
        return default

# ── App enumeration ───────────────────────────────────────────────────────────

def enum_installed_apps() -> List[AppEntry]:
    """
    Enumerate all user-installed apps from three registry hives:
      HKLM 64-bit, HKLM 32-bit (WOW), HKCU.
    Windows system components and update entries are excluded.
    """
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    seen: set  = set()
    apps: list = []

    for hive, reg_path in reg_paths:
        try:
            root = winreg.OpenKey(hive, reg_path)
        except OSError:
            continue

        idx = 0
        while True:
            try:
                sub_name = winreg.EnumKey(root, idx)
                idx += 1
            except OSError:
                break

            try:
                sub = winreg.OpenKey(root, sub_name)
            except OSError:
                continue

            try:
                display = _reg_str(sub, "DisplayName")
                if not display or display in seen:
                    continue
                if _reg_str(sub, "SystemComponent") == "1":
                    continue
                if display.startswith(
                        ("KB", "Update for", "Security Update",
                         "Hotfix", "Service Pack")):
                    continue

                seen.add(display)

                size_kb = 0
                try:
                    size_kb = int(_reg_str(sub, "EstimatedSize", "0") or "0")
                except ValueError:
                    pass

                safe = "".join(
                    c for c in sub_name.lower().replace(" ", "_")
                    if c.isalnum() or c == "_"
                )[:40] or f"app_{len(apps)}"

                app = AppEntry(
                    name             = safe,
                    display_name     = display,
                    publisher        = _reg_str(sub, "Publisher"),
                    install_location = _reg_str(sub, "InstallLocation"),
                    uninstall_string = _reg_str(sub, "UninstallString"),
                    quiet_uninstall  = _reg_str(sub, "QuietUninstallString"),
                    version          = _reg_str(sub, "DisplayVersion"),
                    size_mb          = round(size_kb / 1024, 1),
                )
                app.targets = _build_app_targets(app)
                apps.append(app)
            except Exception:
                pass
            finally:
                try:
                    winreg.CloseKey(sub)
                except Exception:
                    pass

        try:
            winreg.CloseKey(root)
        except Exception:
            pass

    return sorted(apps, key=lambda a: a.display_name.lower())

# ── Per-app cache path detection ──────────────────────────────────────────────

_CACHE_SUBS = (
    "Cache", "cache", "Caches", "CachedData",
    "Temp", "temp", "Logs", "logs",
    "CrashReports", "Crashes", "CrashDumps",
    "GPUCache", "Code Cache", "blob_storage",
    "ShaderCache", "DawnCache", "startupCache",
)

def _build_app_targets(app: AppEntry) -> List[CleanTarget]:
    """
    Auto-detect cache/log/temp folders for one app using Windows 11 path
    conventions.  Only paths that exist on disk are included.
    """
    name       = app.display_name
    short      = name.split()[0]
    found: set = set()
    targets:   List[CleanTarget] = []

    bases = [
        os.path.join(LOCALAPPDATA, name),
        os.path.join(LOCALAPPDATA, short),
        os.path.join(APPDATA,      name),
        os.path.join(APPDATA,      short),
        os.path.join(TEMP,         name),
        os.path.join(TEMP,         short),
    ]
    if app.install_location:
        bases.append(app.install_location)

    for base in bases:
        if not base:
            continue
        for sub in _CACHE_SUBS:
            candidate = os.path.join(base, sub)
            if os.path.isdir(candidate) and candidate not in found:
                found.add(candidate)
                targets.append(CleanTarget(
                    label      = f"{sub}: {candidate}",
                    path       = candidate,
                    kind       = "folder_contents",
                    size_bytes = folder_size(candidate),
                ))
    return targets

# ── System-level targets ──────────────────────────────────────────────────────

def get_system_targets() -> dict:
    """
    Returns { category_label: [CleanTarget, ...] } for every built-in
    Windows 11 clean category.  Sizes start at 0; call scan_system_sizes()
    to populate them before displaying to the user.
    """
    w = WINDIR

    return {
        "Windows Temp": [
            CleanTarget("Windows\\Temp",
                        os.path.join(w, "Temp"), "folder_contents"),
            CleanTarget("User %TEMP%",
                        TEMP, "folder_contents"),
            CleanTarget("Windows Prefetch",
                        os.path.join(w, "Prefetch"), "folder_contents"),
            CleanTarget("Recent Files list",
                        os.path.join(APPDATA, "Microsoft", "Windows", "Recent"),
                        "folder_contents"),
        ],

        "Windows Update Cache": [
            CleanTarget("SoftwareDistribution\\Download",
                        os.path.join(w, "SoftwareDistribution", "Download"),
                        "folder_contents"),
            CleanTarget("SoftwareDistribution DataStore Logs",
                        os.path.join(w, "SoftwareDistribution",
                                     "DataStore", "Logs"),
                        "folder_contents"),
            CleanTarget("WinSxS component cleanup (DISM — takes a few minutes)",
                        "", "action"),
        ],

        "Browser Cache": _build_browser_targets(),

        "Recycle Bin": [
            CleanTarget("Recycle Bin — all drives", "", "action"),
        ],

        "Event Logs": [
            CleanTarget("All Windows Event Logs (wevtutil)", "", "action"),
        ],

        "Thumbnail & Icon Cache": [
            CleanTarget("Explorer thumbnail DB",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "Explorer"),
                        "folder_contents"),
        ],

        "DNS Cache": [
            CleanTarget("DNS resolver cache (ipconfig /flushdns)", "", "action"),
        ],

        "Font Cache": [
            CleanTarget("FontCache (user)",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "FontCache"),
                        "folder_contents"),
            CleanTarget("FontCache (LocalService)",
                        os.path.join(w, "ServiceProfiles", "LocalService",
                                     "AppData", "Local", "FontCache"),
                        "folder_contents"),
        ],

        "Delivery Optimization": [
            CleanTarget("Delivery Optimization cache",
                        os.path.join(w, "SoftwareDistribution",
                                     "DeliveryOptimization"),
                        "folder_contents"),
        ],

        "RAM Optimization": [
            CleanTarget("Empty process working sets (standby RAM)", "", "action"),
        ],

        "Windows Error Reporting": [
            CleanTarget("WER ReportQueue (user)",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "WER", "ReportQueue"),
                        "folder_contents"),
            CleanTarget("WER ReportArchive (user)",
                        os.path.join(LOCALAPPDATA, "Microsoft",
                                     "Windows", "WER", "ReportArchive"),
                        "folder_contents"),
            CleanTarget("WER ReportQueue (system)",
                        os.path.join(PROGRAMDATA, "Microsoft",
                                     "Windows", "WER", "ReportQueue"),
                        "folder_contents"),
        ],

        "Microsoft Teams Cache": [
            CleanTarget("Teams Cache",
                        os.path.join(APPDATA, "Microsoft", "Teams", "Cache"),
                        "folder_contents"),
            CleanTarget("Teams blob_storage",
                        os.path.join(APPDATA, "Microsoft",
                                     "Teams", "blob_storage"),
                        "folder_contents"),
            CleanTarget("Teams GPUCache",
                        os.path.join(APPDATA, "Microsoft", "Teams", "GPUCache"),
                        "folder_contents"),
            CleanTarget("Teams logs",
                        os.path.join(APPDATA, "Microsoft", "Teams", "logs"),
                        "folder_contents"),
        ],

        "Crash Dumps": [
            CleanTarget("User crash dumps",
                        os.path.join(LOCALAPPDATA, "CrashDumps"),
                        "folder_contents"),
            CleanTarget("Windows Minidump",
                        os.path.join(w, "Minidump"),
                        "folder_contents"),
        ],
    }

def _build_browser_targets() -> List[CleanTarget]:
    browsers = {
        "Chrome — Cache":
            os.path.join(LOCALAPPDATA, "Google", "Chrome",
                         "User Data", "Default", "Cache"),
        "Chrome — GPUCache":
            os.path.join(LOCALAPPDATA, "Google", "Chrome",
                         "User Data", "Default", "GPUCache"),
        "Chrome — Code Cache":
            os.path.join(LOCALAPPDATA, "Google", "Chrome",
                         "User Data", "Default", "Code Cache"),
        "Edge — Cache":
            os.path.join(LOCALAPPDATA, "Microsoft", "Edge",
                         "User Data", "Default", "Cache"),
        "Edge — GPUCache":
            os.path.join(LOCALAPPDATA, "Microsoft", "Edge",
                         "User Data", "Default", "GPUCache"),
        "Edge — Code Cache":
            os.path.join(LOCALAPPDATA, "Microsoft", "Edge",
                         "User Data", "Default", "Code Cache"),
        "Firefox — Profiles":
            os.path.join(LOCALAPPDATA, "Mozilla", "Firefox", "Profiles"),
        "Brave — Cache":
            os.path.join(LOCALAPPDATA, "BraveSoftware",
                         "Brave-Browser", "User Data", "Default", "Cache"),
        "Opera — Cache":
            os.path.join(APPDATA, "Opera Software", "Opera Stable", "Cache"),
        "Vivaldi — Cache":
            os.path.join(LOCALAPPDATA, "Vivaldi",
                         "User Data", "Default", "Cache"),
    }
    targets = []
    for label, path in browsers.items():
        if os.path.exists(path):
            kind = "firefox_cache" if "Firefox" in label else "folder_contents"
            targets.append(CleanTarget(label, path, kind, folder_size(path)))
    return targets

# ── Scan sizes ────────────────────────────────────────────────────────────────

def scan_system_sizes(sys_targets: dict,
                      log_cb: Optional[Callable] = None) -> None:
    for _cat, tlist in sys_targets.items():
        for t in tlist:
            if t.path and os.path.isdir(t.path):
                t.size_bytes = folder_size(t.path)
                if log_cb:
                    log_cb(f"  {t.label}: {fmt_size(t.size_bytes)}", "info")

# ── Low-level clean functions ─────────────────────────────────────────────────

def _remove_folder_contents(path: str) -> Tuple[int, str]:
    """Delete everything inside path, keep the folder itself."""
    freed  = 0
    errors: List[str] = []
    if not os.path.isdir(path):
        return 0, ""
    # If backup enabled, copy the folder contents to a timestamped backup
    try:
        if BACKUP_ENABLED and os.path.isdir(path):
            try:
                import datetime as _dt
                bname = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                dest = os.path.join(BACKUP_DIR, bname, os.path.basename(path))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                # copytree will fail if dest exists; copy contents into dest
                shutil.copytree(path, dest)
                # record manifest of backups for potential rollback
                try:
                    import json as _json
                    mf = os.path.join(BACKUP_DIR, bname, "manifest.json")
                    manifest = {dest: path}
                    with open(mf, "w", encoding="utf-8") as _fh:
                        _json.dump(manifest, _fh)
                except Exception:
                    pass
            except Exception:
                # Backup failure shouldn't stop cleaning; continue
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

def _clean_recycle_bin() -> Tuple[int, str]:
    try:
        # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND = 0x0007
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x0007)
        return 0, ""
    except Exception as exc:
        return 0, str(exc)

def _clear_event_logs() -> Tuple[int, str]:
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
            if r.returncode not in (0, 5):   # 5 = access denied, non-fatal
                errors.append(f"{log}:exit{r.returncode}")
        except Exception as exc:
            errors.append(f"{log}:{exc}")
    return 0, ("; ".join(errors) if errors else "")

def _flush_dns() -> Tuple[int, str]:
    try:
        subprocess.run(["ipconfig", "/flushdns"],
                       capture_output=True, timeout=15, check=True)
        return 0, ""
    except Exception as exc:
        return 0, str(exc)

def _optimize_ram() -> Tuple[int, str]:
    """Empty working sets via psutil + kernel32, fall back to PS GC."""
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

def _dism_cleanup() -> Tuple[int, str]:
    try:
        r = subprocess.run(
            ["dism", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
            capture_output=True, text=True, timeout=600)
        return 0, ("" if r.returncode == 0 else r.stderr.strip()[:300])
    except Exception as exc:
        return 0, str(exc)

def _firefox_cache_clean(profiles_dir: str) -> Tuple[int, str]:
    freed  = 0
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
                    sz, err = _remove_folder_contents(p)
                    freed += sz
                    if err:
                        errors.append(err)
    except Exception as exc:
        errors.append(str(exc))
    return freed, ("; ".join(errors[:2]) if errors else "")

# ── Uninstall / reinstall ─────────────────────────────────────────────────────

def uninstall_app(app: AppEntry, log_cb: Callable) -> bool:
    cmd = (app.quiet_uninstall or app.uninstall_string or "").strip()
    if not cmd:
        log_cb(f"  ✗ No uninstaller for {app.display_name}", "error")
        return False
    try:
        if "msiexec" in cmd.lower():
            if "/q" not in cmd.lower():
                cmd += " /qn"
            r = subprocess.run(cmd, capture_output=True,
                               timeout=300, shell=True)
        else:
            # Extract exe path (may be quoted)
            if cmd.startswith('"'):
                exe  = cmd[1:cmd.index('"', 1)]
                rest = cmd[cmd.index('"', 1)+1:].strip()
            else:
                parts = cmd.split(None, 1)
                exe, rest = parts[0], (parts[1] if len(parts) > 1 else "")
            if not any(s in (rest + cmd).lower()
                       for s in ("/s", "/silent", "/quiet", "-s")):
                rest = (rest + " /S").strip()
            r = subprocess.run([exe] + rest.split(),
                               capture_output=True, timeout=300)
        ok = r.returncode == 0
        log_cb(
            f"  {'✓' if ok else '✗'} Uninstall "
            f"{'succeeded' if ok else f'failed (exit {r.returncode})'}: "
            f"{app.display_name}",
            "ok" if ok else "error")
        return ok
    except Exception as exc:
        log_cb(f"  ✗ Uninstall error: {exc}", "error")
        return False

def reinstall_app(app: AppEntry, log_cb: Callable) -> bool:
    path = (app.reinstall_path or "").strip()
    if not path:
        log_cb(f"  ✗ No reinstall path for {app.display_name}", "error")
        return False
    if not os.path.isfile(path):
        log_cb(f"  ✗ Installer not found: {path}", "error")
        return False
    try:
        r = subprocess.run([path, "/S"], capture_output=True, timeout=600)
        ok = r.returncode == 0
        log_cb(
            f"  {'✓' if ok else '✗'} Reinstall "
            f"{'succeeded' if ok else f'failed (exit {r.returncode})'}: "
            f"{app.display_name}",
            "ok" if ok else "error")
        return ok
    except Exception as exc:
        log_cb(f"  ✗ Reinstall error: {exc}", "error")
        return False

# ── Clean session ─────────────────────────────────────────────────────────────

class CleanSession:
    """
    Orchestrates one full cleaning run.
    All output goes through  log_cb(message: str, level: str)
    where level ∈ {'info', 'ok', 'warn', 'error'}.
    """

    def __init__(self, log_cb: Callable):
        self.log         = log_cb
        self.results:    List[CleanResult] = []
        self.total_freed = 0

    def _record(self, label: str, freed: int, error: str = "") -> None:
        ok = not bool(error)
        self.results.append(CleanResult(label, ok, freed, error))
        self.total_freed += freed
        if ok:
            self.log(f"  ✓  {label}  ({fmt_size(freed)} freed)", "ok")
        else:
            self.log(f"  ✗  {label}  — {error}", "error")

    def _run_target(self, t: CleanTarget) -> None:
        self.log(f"  ➜  {t.label}", "info")
        if t.kind == "folder_contents":
            self._record(t.label, *_remove_folder_contents(t.path))
        elif t.kind == "firefox_cache":
            self._record(t.label, *_firefox_cache_clean(t.path))
        elif t.kind == "action":
            label = t.label
            if "Recycle"      in label: self._record(label, *_clean_recycle_bin())
            elif "Event Log"  in label or "wevtutil"  in label:
                self._record(label, *_clear_event_logs())
            elif "DNS"        in label or "flushdns"  in label:
                self._record(label, *_flush_dns())
            elif "RAM"        in label or "working set" in label.lower():
                self._record(label, *_optimize_ram())
            elif "DISM"       in label or "WinSxS"    in label:
                self._record(label, *_dism_cleanup())
            else:
                self.log(f"  ⚠  Unknown action skipped: {label}", "warn")

    def clean_system(self, selected: dict) -> None:
        """selected = { category_name: bool }.  Runs every True category."""
        sys_targets = get_system_targets()
        for cat, enabled in selected.items():
            if not enabled:
                continue
            tlist = sys_targets.get(cat)
            if not tlist:
                continue
            self.log(f"\n── {cat} {'─'*(40-len(cat))}", "info")
            for t in tlist:
                self._run_target(t)

    def clean_app(self, app: AppEntry) -> None:
        self.log(f"\n── App: {app.display_name} {'─'*(36-len(app.display_name))}", "info")
        if app.do_cache:
            if app.targets:
                for t in app.targets:
                    self._run_target(t)
            else:
                self.log("  ⚠  No cache paths detected for this app.", "warn")
        if app.do_data:
            for base in (LOCALAPPDATA, APPDATA):
                for hint in (app.display_name, app.display_name.split()[0]):
                    p = os.path.join(base, hint)
                    if os.path.isdir(p):
                        self._record(f"Full data: {p}",
                                     *_remove_folder_contents(p))
        if app.do_uninstall:
            uninstall_app(app, self.log)
        if app.do_reinstall:
            reinstall_app(app, self.log)

    def summary(self) -> str:
        ok   = sum(1 for r in self.results if r.success)
        fail = sum(1 for r in self.results if not r.success)
        return (f"Finished — {ok} tasks OK, {fail} failed.  "
                f"Total freed: {fmt_size(self.total_freed)}")

# ── Default config & persistence ──────────────────────────────────────────────

DEFAULT_CONFIG: dict = {
    "version": 3,
    "system": {
        "Windows Temp":           True,
        "Windows Update Cache":   True,
        "Browser Cache":          True,
        "Recycle Bin":            True,
        "Event Logs":             False,   # needs Administrator; off by default
        "Thumbnail & Icon Cache": True,
        "DNS Cache":              True,
        "Font Cache":             False,
        "Delivery Optimization":  True,
        "RAM Optimization":       True,
        "Windows Error Reporting":True,
        "Microsoft Teams Cache":  True,
        "Crash Dumps":            False,
    },
    "log_path":      os.path.join(LOCALAPPDATA, "WinCleaner", "cleaner.log"),
    "app_overrides": {},   # app.name → {do_cache, do_data, do_uninstall, reinstall_path}
}

def load_config(path: str = CONFIG_PATH) -> dict:
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            return {
                "version":      saved.get("version", 1),
                "system":       {**DEFAULT_CONFIG["system"],
                                 **saved.get("system", {})},
                "log_path":     saved.get("log_path",
                                          DEFAULT_CONFIG["log_path"]),
                "app_overrides":saved.get("app_overrides", {}),
            }
        except Exception:
            pass
    # Return a deep copy of defaults
    return {
        "version":       DEFAULT_CONFIG["version"],
        "system":        dict(DEFAULT_CONFIG["system"]),
        "log_path":      DEFAULT_CONFIG["log_path"],
        "app_overrides": {},
    }

def save_config(cfg: dict, path: str = CONFIG_PATH) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
    except Exception:
        pass
