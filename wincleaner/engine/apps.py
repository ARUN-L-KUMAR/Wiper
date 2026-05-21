"""Application uninstall and reinstall helpers."""

import os
import subprocess
from typing import Callable

from .models import AppEntry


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
            if cmd.startswith('"'):
                exe = cmd[1:cmd.index('"', 1)]
                rest = cmd[cmd.index('"', 1) + 1:].strip()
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
