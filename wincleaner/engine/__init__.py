"""WinCleaner core engine — cleaning logic with no UI dependencies."""

from .constants import BACKUP_DIR, BACKUP_ENABLED, CONFIG_PATH
from .config import DEFAULT_CONFIG, load_config, save_config
from .models import AppEntry, CleanResult, CleanTarget
from .registry import enum_installed_apps
from .session import CleanSession
from .targets import get_system_targets, scan_system_sizes
from .utils import fmt_size, folder_size

__all__ = [
    "AppEntry",
    "CleanTarget",
    "CleanResult",
    "CleanSession",
    "enum_installed_apps",
    "get_system_targets",
    "scan_system_sizes",
    "folder_size",
    "load_config",
    "save_config",
    "fmt_size",
    "CONFIG_PATH",
    "DEFAULT_CONFIG",
    "BACKUP_ENABLED",
    "BACKUP_DIR",
]
