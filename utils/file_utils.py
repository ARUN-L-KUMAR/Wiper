"""File and folder utility functions."""

import os
import shutil
import hashlib
from pathlib import Path
from typing import List, Tuple, Optional, Generator
from datetime import datetime


def get_folder_size(path: str) -> int:
    """Calculate total size of a folder in bytes."""
    total = 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_file(follow_symlinks=False):
                    total += entry.stat().st_size
                elif entry.is_dir(follow_symlinks=False):
                    total += get_folder_size(entry.path)
            except (OSError, PermissionError):
                continue
    except (OSError, PermissionError):
        pass
    return total


def format_size(size_bytes: int) -> str:
    """Format bytes to human-readable string."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 ** 3:
        return f"{size_bytes / (1024 ** 2):.1f} MB"
    else:
        return f"{size_bytes / (1024 ** 3):.2f} GB"


def safe_delete(path: str, use_recycle: bool = True) -> Tuple[bool, str]:
    """Safely delete a file or folder."""
    try:
        p = Path(path)
        if not p.exists():
            return True, "Already removed"

        if use_recycle:
            try:
                import win32file
                import win32con
                from win32com.shell import shell, shellcon
                shell.SHFileOperation((
                    0,
                    shellcon.FO_DELETE,
                    str(p),
                    None,
                    shellcon.FOF_ALLOWUNDO | shellcon.FOF_NOCONFIRMATION | shellcon.FOF_SILENT,
                    None,
                    None,
                ))
                return True, "Moved to recycle bin"
            except ImportError:
                pass

        if p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        return True, "Deleted"
    except Exception as e:
        return False, str(e)


def find_files(path: str, extensions: Optional[List[str]] = None,
               min_size: int = 0, max_size: int = 0) -> Generator[str, None, None]:
    """Find files matching criteria."""
    try:
        for root, _, files in os.walk(path):
            for fname in files:
                fpath = os.path.join(root, fname)
                try:
                    if extensions:
                        if not any(fname.lower().endswith(ext.lower()) for ext in extensions):
                            continue
                    size = os.path.getsize(fpath)
                    if min_size and size < min_size:
                        continue
                    if max_size and size > max_size:
                        continue
                    yield fpath
                except (OSError, PermissionError):
                    continue
    except (OSError, PermissionError):
        pass


def file_hash(path: str, block_size: int = 65536) -> Optional[str]:
    """Calculate MD5 hash of a file."""
    try:
        hasher = hashlib.md5()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(block_size), b""):
                hasher.update(block)
        return hasher.hexdigest()
    except (OSError, PermissionError):
        return None


def find_duplicates(paths: List[str], min_size: int = 1024) -> dict:
    """Find duplicate files by hash."""
    size_map: dict = {}
    for path in paths:
        for fpath in find_files(path, min_size=min_size):
            try:
                size = os.path.getsize(fpath)
                size_map.setdefault(size, []).append(fpath)
            except OSError:
                continue

    duplicates = {}
    for size, files in size_map.items():
        if len(files) < 2:
            continue
        hash_map: dict = {}
        for fpath in files:
            h = file_hash(fpath)
            if h:
                hash_map.setdefault(h, []).append(fpath)
        for h, group in hash_map.items():
            if len(group) > 1:
                duplicates[h] = group
    return duplicates


def find_empty_folders(path: str) -> List[str]:
    """Find empty directories."""
    empty = []
    try:
        for root, dirs, files in os.walk(path, topdown=False):
            if not dirs and not files:
                empty.append(root)
    except (OSError, PermissionError):
        pass
    return empty


def find_large_files(path: str, min_size_mb: int = 100) -> List[Tuple[str, int]]:
    """Find files larger than threshold."""
    min_bytes = min_size_mb * 1024 * 1024
    large = []
    for fpath in find_files(path, min_size=min_bytes):
        try:
            large.append((fpath, os.path.getsize(fpath)))
        except OSError:
            continue
    return sorted(large, key=lambda x: x[1], reverse=True)


def backup_folder(source: str, dest: str) -> Tuple[bool, str]:
    """Backup a folder to destination."""
    try:
        dest_path = Path(dest) / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        shutil.copytree(source, dest_path)
        return True, str(dest_path)
    except Exception as e:
        return False, str(e)


def is_protected_path(path: str, protected: List[str]) -> bool:
    """Check if path is in protected list."""
    norm = os.path.normpath(path).lower()
    for p in protected:
        if norm.startswith(os.path.normpath(p).lower()):
            return True
    return False
