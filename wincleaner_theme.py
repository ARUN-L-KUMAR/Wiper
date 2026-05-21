"""Shared theme and helper utilities for WinCleaner."""

import ctypes
import os
import sys

BG       = "#07111f"
SURF     = "#0e1728"
CARD     = "#131d33"
CARD2    = "#18233b"
BORDER   = "#253250"
ACCENT   = "#4fd1ff"
RED      = "#ff6676"
GREEN    = "#34d399"
AMBER    = "#ffbf4d"
PURPLE   = "#c084fc"
TEXT     = "#eef4ff"
DIM      = "#8c9ab6"
MUTE     = "#55627d"

F        = ("Segoe UI", 10)
FB       = ("Segoe UI", 10, "bold")
FH       = ("Segoe UI", 14, "bold")
FBIG     = ("Segoe UI", 20, "bold")
FM       = ("Consolas",  9)
FSM      = ("Segoe UI",  8)
FXSM     = ("Segoe UI",  7)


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
        return False
