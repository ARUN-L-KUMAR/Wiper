"""Core data structures for cleaning targets and results."""

import datetime
from dataclasses import dataclass, field
from typing import List


@dataclass
class CleanTarget:
    """One cleanable item — either a file-system path or a named action."""
    label: str
    path: str
    kind: str
    size_bytes: int = 0
    cleaned: bool = False
    error: str = ""


@dataclass
class AppEntry:
    """An installed application discovered from the Windows registry."""
    name: str
    display_name: str
    publisher: str = ""
    install_location: str = ""
    uninstall_string: str = ""
    quiet_uninstall: str = ""
    version: str = ""
    size_mb: float = 0.0
    targets: List[CleanTarget] = field(default_factory=list)
    do_cache: bool = True
    do_data: bool = False
    do_uninstall: bool = False
    do_reinstall: bool = False
    reinstall_path: str = ""


@dataclass
class CleanResult:
    label: str
    success: bool
    freed_bytes: int = 0
    error: str = ""
    timestamp: str = field(
        default_factory=lambda: datetime.datetime.now().strftime("%H:%M:%S"))
