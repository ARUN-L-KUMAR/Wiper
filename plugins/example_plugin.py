"""Example cleanup plugin."""

PLUGIN_NAME = "Example Cleanup Plugin"
PLUGIN_VERSION = "1.0.0"
PLUGIN_DESCRIPTION = "Demonstrates the plugin architecture for custom cleanup modules"


def register_handlers():
    return {
        "clean_temp_downloads": clean_temp_downloads,
        "clean_old_logs": clean_old_logs,
    }


def clean_temp_downloads(config=None):
    """Clean .tmp files from Downloads folder."""
    import os
    from utils.file_utils import safe_delete, get_folder_size

    downloads = os.path.join(os.environ.get("USERPROFILE", ""), "Downloads")
    freed = 0
    count = 0
    if os.path.isdir(downloads):
        for fname in os.listdir(downloads):
            if fname.endswith(".tmp"):
                fpath = os.path.join(downloads, fname)
                try:
                    size = os.path.getsize(fpath)
                    success, _ = safe_delete(fpath)
                    if success:
                        freed += size
                        count += 1
                except OSError:
                    pass
    return {"freed_bytes": freed, "files_removed": count}


def clean_old_logs(max_age_days=30):
    """Remove log files older than specified days."""
    import os
    from datetime import datetime, timedelta
    from utils.file_utils import safe_delete

    cutoff = datetime.now() - timedelta(days=max_age_days)
    removed = 0
    log_dirs = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp"),
    ]
    for log_dir in log_dirs:
        if not os.path.isdir(log_dir):
            continue
        for fname in os.listdir(log_dir):
            if fname.endswith(".log"):
                fpath = os.path.join(log_dir, fname)
                try:
                    mtime = datetime.fromtimestamp(os.path.getmtime(fpath))
                    if mtime < cutoff:
                        safe_delete(fpath)
                        removed += 1
                except OSError:
                    pass
    return {"files_removed": removed}
