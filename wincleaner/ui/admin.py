"""Administrator elevation helpers."""

import ctypes
import os
import sys

from tkinter import messagebox

def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    """Request elevation and relaunch the current script through UAC."""
    if is_admin():
        return True

    try:
        script = os.path.abspath(sys.argv[0])
        params = f'"{script}"'
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, os.getcwd(), 1)
        return rc > 32
    except Exception:
        messagebox.showerror(
            "Administrator Required",
            "Windows could not start an elevated session for WinCleaner.\n\n"
            "Right-click WinCleaner.py and choose Run as administrator.")
        return False
