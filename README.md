# PC Optimizer Pro

A fully customizable, production-grade **Windows Desktop Automation Tool** built with Python and PyQt6. Combines system cleaning, app data management, browser cleaning, RAM optimization, automation workflows, and app uninstall/reinstall into one modern dashboard.

## Features

- **Dashboard** — Real-time CPU, RAM, GPU, disk monitoring with cleanup recommendations
- **App Detection** — Registry, Program Files, AppData, Microsoft Store, portable apps
- **Per-App Control** — Clean cache/temp/logs, kill processes, backup/restore, uninstall/reinstall
- **System Cleaner** — Temp files, prefetch, recycle bin, DNS cache, duplicate finder, large file analyzer
- **Browser Cleaner** — Chrome, Edge, Firefox, Brave, Opera (cache, cookies, history, sessions)
- **RAM Optimizer** — Working set cleanup, idle process termination, memory compression
- **Automation Engine** — JSON profiles, scheduled tasks, conditional workflows, watchdog mode
- **Full Customization** — Themes, accent colors, fonts, transparency, per-app rules, QSS import/export
- **Safety** — Admin detection, restore points, safe delete, protected folders, backup before delete
- **Logging** — SQLite logs, CSV/JSON reports, automation history

## Requirements

- Windows 10/11
- Python 3.12+
- Administrator privileges (recommended for full functionality)

## Installation

```bash
cd App
pip install -r requirements.txt
python main.py
```

## Project Structure

```
App/
├── main.py                 # Application entry point
├── requirements.txt
├── README.md
├── core/                   # Config, events, plugins, workers
│   ├── config_manager.py
│   ├── event_system.py
│   ├── plugin_manager.py
│   └── worker_manager.py
├── services/               # Business logic layer
│   ├── app_detector.py
│   ├── automation_engine.py
│   ├── backup_manager.py
│   ├── browser_cleaner.py
│   ├── cleaning_engine.py
│   ├── ram_optimizer.py
│   ├── safety_manager.py
│   ├── system_monitor.py
│   └── uninstaller.py
├── gui/                    # PyQt6 UI
│   ├── main_window.py
│   ├── theme_engine.py
│   └── pages/
├── widgets/                # Reusable UI components
├── utils/                  # File, registry, process utilities
├── database/               # SQLite logging
├── profiles/               # Automation profile JSON files
├── configs/                # Application configuration
├── themes/                 # Custom QSS themes
├── plugins/                # Extensible cleanup modules
└── logs/                   # Runtime logs and database
```

## Automation Profiles

Profiles are JSON files in `profiles/`. Example:

```json
{
  "profile_name": "Gaming Cleanup",
  "apps": ["Discord", "Steam"],
  "actions": {
    "clear_cache": true,
    "optimize_ram": true,
    "delete_logs": true
  },
  "custom_rules": {
    "skip_if_running": false,
    "backup_before_delete": true
  }
}
```

Schedule a profile: `daily 03:00`, `hourly`, or `every 30 minutes`

## Customization

### Themes
- Settings → Appearance → Apply Theme
- Export/import themes as JSON
- Drop custom `.qss` files in `themes/`

### Per-App Rules
- Select an app → App Control → Custom Rules
- Add folders to clean, exclusions, custom scripts, reinstall sources

### Plugins
Create a file in `plugins/` with `register_handlers()`:

```python
PLUGIN_NAME = "My Plugin"

def register_handlers():
    return {"my_action": my_cleanup_fn}
```

## Safety

- Protected system folders cannot be deleted
- Safe delete mode sends files to Recycle Bin
- Optional restore point before cleanup
- Backup before destructive operations
- Confirmation dialogs for uninstall/delete-all

## Future Scalability

- **Cloud sync** for profiles and settings
- **Community profile marketplace**
- **WMI/GPU monitoring** for AMD/Intel GPUs
- **Visual drag-and-drop** automation builder
- **Windows Service** mode for background watchdog
- **REST API** for remote automation triggers
- **Multi-language** UI support

## License

Open source — use and extend freely.
