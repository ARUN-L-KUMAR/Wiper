"""Windows environment paths and global engine settings."""

import os
import tempfile

APPDATA = os.environ.get("APPDATA", "")
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")
TEMP = os.environ.get("TEMP", tempfile.gettempdir())
USERPROFILE = os.environ.get("USERPROFILE", "")
WINDIR = os.environ.get("WINDIR", r"C:\Windows")
PROGRAMDATA = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
SYSTEMDRIVE = os.environ.get("SYSTEMDRIVE", "C:")
CONFIG_PATH = os.path.join(LOCALAPPDATA, "WinCleaner", "config.json")

BACKUP_ENABLED = False
BACKUP_DIR = os.path.join(LOCALAPPDATA, "WinCleaner", "backups")
