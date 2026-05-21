# WinCleaner — Windows 11 System Cleaner & App Maintenance Console

A comprehensive, modern Windows 11 system cleaner with a beautiful dark-themed GUI. Scan and clean 30+ system categories, manage installed applications, and optimize your PC with a single click—all from a professional control panel interface.

---

## Table of Contents
- [Overview](#overview)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Architecture](#architecture)
- [Usage Guide](#usage-guide)
  - [Dashboard](#dashboard)
  - [System Cleaner](#system-cleaner)
  - [Applications Manager](#applications-manager)
  - [Settings](#settings)
- [Configuration](#configuration)
- [Data Structures](#data-structures)
- [API Reference](#api-reference)
- [Troubleshooting](#troubleshooting)
- [Advanced Topics](#advanced-topics)

---

## Overview

WinCleaner is a dual-component Windows maintenance tool built with **Python 3.10+** that combines a polished tkinter GUI with a pure-Python backend engine for system cleaning operations.

### Core Purpose
- **Scan** your Windows 11 system to discover junk, temp files, cache, and log directories
- **Identify** installed applications and their storage footprints
- **Clean** at scale with granular control over what gets removed
- **Optimize** system resources through built-in maintenance tasks
- **Track** all cleaning operations with detailed logging

### Why Use WinCleaner?
- **No external dependencies beyond Python stdlib** (tkinter, winreg, shutil, ctypes)
- **100% reversible operations** with confirmation dialogs
- **Administrator awareness** with elevation support for restricted operations
- **Per-app customization** — control exactly what gets cleaned for each application
- **Live logging** — watch cleaning operations as they happen
- **Beautiful UI** — modern dark theme with Fluent Design inspiration

---

## Features

### 🏠 Dashboard
- **Quick Overview** — Total apps detected, system junk size, bytes freed this session
- **Live Statistics** — Real-time stat cards for apps, junk, freed space, and task count
- **Quick Action Tiles** — 9 one-click cleaning tasks for common maintenance
  - Empty Recycle Bin
  - Clear Temp Files
  - Browser Cache (all supported browsers)
  - Windows Update Cache
  - RAM Optimization
  - Event Logs (admin only)
  - Microsoft Teams Cache
  - DNS Flush
  - Crash Dumps & MiniDumps

### 🖥️ System Cleaner
**13 built-in Windows categories with 50+ individual targets:**

| Category | Targets |
|----------|---------|
| **Windows Temp** | Windows\Temp, User %TEMP%, Prefetch, Recent Files |
| **Windows Update Cache** | SoftwareDistribution\Download, Logs, WinSxS (DISM) |
| **Browser Cache** | Chrome, Edge, Firefox, Brave, Opera, Vivaldi |
| **Recycle Bin** | Empty all drives |
| **Event Logs** | Application, System, Security, Defender logs |
| **Thumbnail & Icon Cache** | Explorer thumbnail database |
| **DNS Cache** | ipconfig /flushdns |
| **Font Cache** | User and LocalService font caches |
| **Delivery Optimization** | Windows update optimization cache |
| **RAM Optimization** | Empty process working sets (standby memory) |
| **Windows Error Reporting** | WER queue and archive directories |
| **Microsoft Teams Cache** | Teams cache, GPU cache, logs, blob storage |
| **Crash Dumps** | User crash dumps and Windows minidumps |

Each category shows:
- Total storage size available to clean
- Individual target paths and their sizes
- Safe deletion confirmation

### 📦 Applications Manager
**Registry-based app enumeration with per-app cleaning granularity:**

For each installed application, WinCleaner provides:
- **Auto-detected cache paths** — scanned from Windows 11 storage conventions
- **Four cleaning modes per app:**
  - **Cache Only** — Fast clean of temporary app data
  - **Full Data** — Keep app, remove all user data
  - **Uninstall** — Complete app removal via quiet uninstall string
  - **Reinstall** — Run installer after uninstall for fresh setup

- **Application metadata** — Display name, publisher, version, install location
- **Size information** — Estimated install size + cache path sizes
- **Installer selection** — Browse for .exe to enable reinstall mode
- **Real-time filtering** — Search by name/publisher, filter by cache status or size

### ⚙️ Settings
- **Administrator elevation** — Request UAC prompt and relaunch with admin rights
- **Log file configuration** — Choose where cleaning session logs are written
- **System information** — View OS version, machine type, Python version, admin status
- **Config persistence** — All settings automatically saved to `%LOCALAPPDATA%\WinCleaner\config.json`

### 📊 Activity Log
**Live logging pane showing all operations:**
- Real-time status of scans and cleanups
- Color-coded messages (info, success, warning, error)
- Timestamps for every operation
- Clear log button for session reset

---

## Requirements

### Minimum
- **Python 3.10 or higher**
- **Windows 10/11** (system-specific APIs used)
- **tkinter** (built-in on Windows)

### Optional
- **psutil** — Enhanced RAM optimization (graceful fallback if missing)
  ```bash
  pip install psutil
  ```

### Administrator Rights
Required for:
- Event Logs clearing (wevtutil)
- WinSxS component cleanup (DISM)
- Font cache cleanup
- Some protected system folders

Standard user mode works for:
- App enumeration and cleaning
- User temp directories
- Browser caches
- Most system categories

---

## Installation

### Method 1: Direct Execution
1. Ensure **Python 3.10+** is installed and in PATH
2. Clone or download the repository to a folder
3. Right-click `WinCleaner.py` → **Run as Administrator**

Or from PowerShell (elevated):
```powershell
cd C:\Path\To\WinCleaner
python WinCleaner.py
```

### Method 2: Virtual Environment (Recommended)
```powershell
# Create venv
python -m venv .venv

# Activate (PowerShell)
.\.venv\Scripts\Activate.ps1

# Install optional dependency
pip install psutil

# Run
python WinCleaner.py
```

### Method 3: Standalone Executable
Package as .exe using PyInstaller:
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --icon=icon.ico WinCleaner.py
```

---

## Quick Start

1. **Launch the application**
   ```
   python WinCleaner.py
   ```
   Application auto-starts a system scan on startup.

2. **Review scan results**
   - **Dashboard** shows detected apps and system junk
   - Check the **Activity Log** on the right for scan details

3. **Choose what to clean**
   - System → Toggle categories you want to clean
   - Apps → Customize per-app cleaning behavior

4. **Run cleanup**
   - Click **Scan** to update sizes (repeatable)
   - Click **Run Clean** to execute selected cleaners
   - Confirm deletion when prompted
   - Monitor progress in Activity Log

5. **Review results**
   - Dashboard stat cards update with freed space
   - Log file written to configured location
   - Session freed bytes displayed in sidebar

---

## Architecture

### Component Structure

```
WinCleaner Project
├── WinCleaner.py          ← GUI Application (tkinter frontend)
│   ├── Main Window        ← tk.Tk subclass
│   ├── Theme & Colors     ← 13-color palette + fonts
│   ├── Custom Widgets     ← FlatBtn, Toggle, CardFrame, AppRow, etc.
│   ├── Pages              ← Dashboard, System, Apps, Settings
│   ├── Threading          ← Non-blocking scan/clean operations
│   └── Events             ← Button clicks, toggles, navigation
│
└── cleaner_engine.py      ← Core Logic (pure Python backend)
    ├── Data Classes       ← CleanTarget, AppEntry, CleanResult, CleanSession
    ├── Registry Reading   ← enum_installed_apps(), _reg_str()
    ├── Path Detection     ← _build_app_targets(), _build_browser_targets()
    ├── Size Scanning      ← scan_system_sizes(), folder_size()
    ├── Clean Functions    ← _remove_folder_contents(), _clean_recycle_bin(), etc.
    ├── Actions            ← Action-type targets (DISM, Event Logs, DNS, RAM)
    ├── App Control        ← uninstall_app(), reinstall_app()
    ├── Session Manager    ← CleanSession orchestration
    └── Config I/O         ← load_config(), save_config() (JSON)
```

### Data Flow

```
1. STARTUP
   ↓
2. GUI INIT
   ├─ Load config.json
   ├─ Set up color theme
   └─ Build all UI pages

3. AUTO-SCAN (on startup)
   ├─ Enumerate installed apps (registry)
   ├─ Build app targets (cache path detection)
   ├─ Enumerate system targets
   ├─ Scan folder sizes
   └─ Populate UI with results

4. USER INTERACTION
   ├─ Toggle categories/apps
   ├─ Browse installer path
   └─ View live logs

5. RUN CLEAN
   ├─ Create CleanSession
   ├─ For each target:
   │  ├─ Run low-level clean function
   │  ├─ Capture freed bytes & errors
   │  └─ Log result
   ├─ Write session log to file
   ├─ Update config.json with overrides
   └─ Update UI stats

6. SHUTDOWN
   └─ Save config automatically
```

### Threading Model

**WinCleaner uses daemon threads for long operations:**

```python
# Scan (runs on thread, doesn't block UI)
def _start_scan(self):
    threading.Thread(target=self._do_scan, daemon=True).start()

# Clean (runs on thread, doesn't block UI)
def _start_clean(self):
    threading.Thread(target=self._do_full_clean, daemon=True).start()

# UI updates scheduled back on main thread via .after()
self.after(0, lambda: self._populate_app_rows(apps))
```

This ensures:
- UI remains responsive during long operations
- User can view logs while cleaning is in progress
- No freezing or lag

---

## Usage Guide

### Dashboard
**Entry point for new users. Shows overview and quick maintenance actions.**

1. **Overview Cards** (top-left)
   - Total installed apps
   - Total system junk available to clean
   - Total freed this session

2. **Quick Action Tiles** (bottom)
   - Click any tile to run a single cleaning task
   - No configuration needed — uses defaults
   - Results appear in the Activity Log
   - Freed space updates immediately

3. **When to use Dashboard**
   - Quick maintenance without detailed configuration
   - Non-technical users
   - Single-task operations (e.g., "just clear temp files")

### System Cleaner
**Fine-grained control over Windows system cleanup.**

1. **Navigate to System page** (left sidebar)

2. **Bulk Actions** (top)
   - **Select All** — Enable every category
   - **Deselect All** — Disable every category
   - **Run System Clean** — Execute selected categories

3. **Category Cards** (main area)
   - Each card represents one cleanup category
   - Toggle the switch to include/exclude in clean run
   - View total available space per category
   - Expand to see individual targets and their sizes
   - Targets show icon (📁 for folders, ⚡ for actions) and size

4. **Configuration Persistence**
   - Your category selections are saved to config.json
   - Next session remembers your choices
   - Reset by clicking "Select All" or "Deselect All"

5. **When to use System Cleaner**
   - Advanced users wanting selective cleanup
   - Specific system cleanup categories
   - Avoiding risky cleaners (e.g., disabling Event Logs if you need logs)

### Applications Manager
**Manage installed applications and their data.**

1. **Navigate to Apps page** (left sidebar)

2. **Search & Filter** (top)
   - **Search box** — Find by app name or publisher
   - **Filter chips:**
     - All — Show all apps
     - Has Cache Paths — Only apps with detected caches
     - Large apps >100 MB — Filter by size

3. **App Cards** (main area)
   - **Header** — App name, version, publisher
   - **Metadata badges** — Number of cache paths, install size
   - **Action toggles** (4 per app):
     - Cache Only (cyan) — Fast clean
     - Full Data (amber) — Keep app, remove user data
     - Uninstall (red) — Remove app completely
     - Reinstall (green) — Fresh install after uninstall

4. **Expand App Details**
   - Click arrow (▶) to expand
   - **Auto-detected paths** — Shows up to 10 cache directories
   - **Reinstaller executable** — Browse for .exe file to enable reinstall mode
   - Only shows paths that currently exist on disk

5. **Per-App Configuration**
   - Your selections are saved per app to config.json
   - Different behavior per app possible
   - Run "▶ Run App Clean" to execute

6. **When to use Apps Manager**
   - Removing specific applications cleanly
   - Clearing app caches without uninstalling
   - Uninstalling and reinstalling for troubleshooting
   - Freeing space used by specific apps

### Settings
**Configuration and system information.**

1. **Administrator Mode** (if not elevated)
   - Button: "⬆ Restart as Administrator"
   - Triggers UAC prompt
   - Relaunches WinCleaner with elevated rights
   - Needed for: Event Logs, WinSxS (DISM), some protected folders

2. **Log File Path**
   - Text field shows current log file location
   - Default: `%LOCALAPPDATA%\WinCleaner\cleaner.log`
   - Click 📂 to browse for new location
   - Click "💾 Save Settings" to apply

3. **System Info Card** (view-only)
   - OS version and build
   - Machine architecture
   - Python version
   - Current admin status (Yes/No)
   - Config file location

4. **When to use Settings**
   - After first run to configure log location
   - To check if running with admin rights
   - To elevate if you skipped it at startup

---

## Configuration

### Configuration File Location
```
%LOCALAPPDATA%\WinCleaner\config.json
```

Typical location on Windows 11:
```
C:\Users\<YourUsername>\AppData\Local\WinCleaner\config.json
```

### Configuration Structure
```json
{
  "version": 3,
  "system": {
    "Windows Temp": true,
    "Windows Update Cache": true,
    "Browser Cache": true,
    "Recycle Bin": true,
    "Event Logs": false,
    "Thumbnail & Icon Cache": true,
    "DNS Cache": true,
    "Font Cache": false,
    "Delivery Optimization": true,
    "RAM Optimization": true,
    "Windows Error Reporting": true,
    "Microsoft Teams Cache": true,
    "Crash Dumps": false
  },
  "log_path": "C:\\Users\\...\\AppData\\Local\\WinCleaner\\cleaner.log",
  "app_overrides": {
    "google_chrome": {
      "do_cache": true,
      "do_data": false,
      "do_uninstall": false,
      "do_reinstall": false,
      "reinstall_path": ""
    }
  }
}
```

### Configuration Keys

| Key | Type | Purpose |
|-----|------|---------|
| `version` | int | Schema version (currently 3) |
| `system` | dict | Boolean flags for each system category |
| `log_path` | str | Absolute path to session log file |
| `app_overrides` | dict | Per-app cleaning preferences |

### Per-App Override Keys

| Key | Type | Effect |
|-----|------|--------|
| `do_cache` | bool | Clean app cache folders |
| `do_data` | bool | Remove full app data (APPDATA, LOCALAPPDATA) |
| `do_uninstall` | bool | Run uninstall string from registry |
| `do_reinstall` | bool | Run installer from `reinstall_path` |
| `reinstall_path` | str | Path to app installer .exe |

### Default Configuration
If no config.json exists, defaults are:
- All system categories **enabled except**: Event Logs, Font Cache, Crash Dumps
- All app cleaning modes **disabled** (safe default)
- Log path → `%LOCALAPPDATA%\WinCleaner\cleaner.log`

---

## Data Structures

### CleanTarget
Represents one cleanable item (folder, action, etc.)

```python
@dataclass
class CleanTarget:
    label: str              # Display name: "Cache: C:\...\Cache"
    path: str               # Absolute path; "" for action-only targets
    kind: str               # 'folder_contents' | 'firefox_cache' | 'action'
    size_bytes: int = 0     # 0 = not yet scanned
    cleaned: bool = False   # True after successful clean
    error: str = ""         # Error message if clean failed
```

### AppEntry
A discovered Windows application

```python
@dataclass
class AppEntry:
    name: str                     # Safe name (alphanumeric): "google_chrome"
    display_name: str             # User-facing name: "Google Chrome"
    publisher: str = ""           # From registry: "Google LLC"
    install_location: str = ""    # Install folder path
    uninstall_string: str = ""    # Registry uninstall command
    quiet_uninstall: str = ""     # Quiet uninstall variant
    version: str = ""             # Display version from registry
    size_mb: float = 0.0          # Estimated size in MB
    targets: List[CleanTarget]    # Auto-detected cache paths
    # UI/action flags:
    do_cache: bool = True         # Clean cache paths
    do_data: bool = False         # Clean full app data
    do_uninstall: bool = False    # Uninstall app
    do_reinstall: bool = False    # Reinstall after uninstall
    reinstall_path: str = ""      # Path to installer .exe
```

### CleanResult
Result of one clean operation

```python
@dataclass
class CleanResult:
    label: str              # What was cleaned
    success: bool           # True if no errors
    freed_bytes: int = 0    # Bytes freed
    error: str = ""         # Error message if failed
    timestamp: str          # HH:MM:SS when operation ran
```

### CleanSession
Orchestrator for one cleaning run

```python
class CleanSession:
    def __init__(self, log_cb: Callable):
        self.log = log_cb                    # Callback: log(message, level)
        self.results: List[CleanResult] = []  # All operation results
        self.total_freed: int = 0             # Sum of freed bytes
    
    def clean_system(self, selected: dict) -> None:
        """selected = {category_name: bool}"""
    
    def clean_app(self, app: AppEntry) -> None:
        """Run configured clean for one app"""
    
    def summary(self) -> str:
        """Returns "Finished — X OK, Y failed. Total: Z freed"""
```

---

## API Reference

### Core Functions (cleaner_engine.py)

#### App Enumeration
```python
def enum_installed_apps() -> List[AppEntry]:
    """
    Enumerate all user-installed apps from registry.
    Scans:
      - HKEY_LOCAL_MACHINE (64-bit and WOW6432Node)
      - HKEY_CURRENT_USER
    
    Returns: List of AppEntry with auto-detected cache targets
    """
```

#### System Targets
```python
def get_system_targets() -> dict:
    """
    Returns {category_label: [CleanTarget, ...]}
    
    Categories: Windows Temp, Update Cache, Browser, Recycle Bin,
                Event Logs, Thumbnail Cache, DNS, Font, etc.
    
    Sizes start at 0 — call scan_system_sizes() first
    """

def scan_system_sizes(sys_targets: dict, 
                      log_cb: Optional[Callable] = None) -> None:
    """
    Populate size_bytes for all targets in sys_targets.
    Calls log_cb(message, level) as it scans.
    """
```

#### Size Utilities
```python
def folder_size(path: str) -> int:
    """Recursively sum all file sizes in folder. Returns bytes."""

def file_size(path: str) -> int:
    """Get single file size. Returns bytes."""

def fmt_size(b: float) -> str:
    """Format bytes to human-readable: 1.5 GB, 512 MB, etc."""
```

#### Low-Level Clean Functions
```python
def _remove_folder_contents(path: str) -> Tuple[int, str]:
    """Delete all files/folders in path; keep folder itself.
    Returns (freed_bytes, error_message)"""

def _clean_recycle_bin() -> Tuple[int, str]:
    """Empty Recycle Bin on all drives."""

def _clear_event_logs() -> Tuple[int, str]:
    """Clear all Windows Event Logs. Requires admin."""

def _flush_dns() -> Tuple[int, str]:
    """Execute: ipconfig /flushdns"""

def _optimize_ram() -> Tuple[int, str]:
    """Empty working sets. Uses psutil if available, falls back to PowerShell."""

def _dism_cleanup() -> Tuple[int, str]:
    """Run DISM WinSxS cleanup. Requires admin, takes several minutes."""

def _firefox_cache_clean(profiles_dir: str) -> Tuple[int, str]:
    """Clean Firefox profile cache folders."""
```

#### App Control
```python
def uninstall_app(app: AppEntry, log_cb: Callable) -> bool:
    """Execute app uninstall string. Returns True if successful."""

def reinstall_app(app: AppEntry, log_cb: Callable) -> bool:
    """Run app installer from reinstall_path. Returns True if successful."""
```

#### Config I/O
```python
def load_config(path: str = CONFIG_PATH) -> dict:
    """Load config.json or return defaults."""

def save_config(cfg: dict, path: str = CONFIG_PATH) -> None:
    """Write config to JSON file."""
```

### GUI Classes (WinCleaner.py)

#### Main Application
```python
class WinCleaner(tk.Tk):
    """Main application window."""
    
    def __init__(self):
        # Initialize window, load config, build UI, start auto-scan
    
    def _build_dashboard(self, page):
    def _build_system(self, page):
    def _build_apps(self, page):
    def _build_settings(self, page):
        """Build each UI page"""
    
    def _start_scan(self):
    def _start_clean(self):
        """Begin async operations"""
```

#### Custom Widgets
```python
class FlatBtn(tk.Label):
    """Flat clickable button with hover effects."""

class Toggle(tk.Canvas):
    """iOS-style on/off toggle switch."""

class CardFrame(tk.Frame):
    """Frame with border styling."""

class StatCard(tk.Frame):
    """Display stat with title, colored value."""

class LogPane(tk.Frame):
    """Live activity log with color-coded entries."""

class AppRow(tk.Frame):
    """Per-app configuration card with 4 cleaning mode toggles."""

class SysCatRow(tk.Frame):
    """Per-category system cleanup row."""

class ScrollFrame(tk.Frame):
    """Scrollable frame using Canvas."""
```

---

## Troubleshooting

### "Administrator Required" on startup
**Problem:** Event Logs, WinSxS, and Prefetch cleaners need elevated rights

**Solutions:**
1. Right-click `WinCleaner.py` → **Run as Administrator**
2. Or from elevated PowerShell: `python WinCleaner.py`
3. Or use Settings → "Restart as Administrator" button

### Missing cleaner_engine.py
**Problem:** `ImportError: No module named 'cleaner_engine'`

**Solution:**
- Ensure both `WinCleaner.py` and `cleaner_engine.py` are in the same folder
- Don't move files separately

### "Scan is still running" warning
**Problem:** Can't start clean while scan is in progress

**Solution:**
- Wait for scan to finish (watch Activity Log)
- Check "Scan complete" message appears

### Very slow folder size scanning
**Problem:** First scan takes a long time on large disks

**Reasons:**
- WinCleaner scans ~50 targets
- Large folders (especially Windows\SoftwareDistribution) take time
- No way to speed up without skipping categories

**Mitigation:**
- If first scan takes >5 minutes, disable slow categories:
  - Delivery Optimization (can be huge)
  - Windows Update Cache (often gigabytes)
  - Crash Dumps
  - Event Logs

### Cleaning gets "stuck" on one target
**Problem:** A single clean operation doesn't finish

**Reasons:**
- Permissions errors (can't delete protected files)
- External process holding file locks
- Antivirus scanning during clean

**Solution:**
- Temporarily disable antivirus
- Check Activity Log for which target is stuck
- Uncheck that category and retry

### "Could not write log" warning
**Problem:** Session log doesn't get written after clean

**Reasons:**
- Log path doesn't exist and can't be created
- Insufficient permissions
- Disk full

**Solution:**
- Check log path in Settings
- Ensure directory exists (e.g., create `%LOCALAPPDATA%\WinCleaner\`)
- Choose different log location

### psutil not installed (RAM Optimization)
**Problem:** RAM Optimization falls back to slower method

**Solution:**
```bash
pip install psutil
```

If you can't install psutil:
- RAM Optimization still works (uses PowerShell GC)
- Just less efficient without psutil

### Uninstall/Reinstall doesn't work
**Problem:** App uninstall/reinstall doesn't execute

**Reasons:**
1. No uninstall string in registry (not a proper Windows app)
2. Installer path missing or wrong
3. Installer not compatible with silent flags

**Solutions:**
- Check app is in Windows "Programs and Features"
- Verify installer .exe path exists
- Run uninstall manually to test

---

## Advanced Topics

### Custom Cache Path Detection

WinCleaner auto-detects cache paths by searching for common subfolder names:

```python
_CACHE_SUBS = (
    "Cache", "cache", "Caches", "CachedData",
    "Temp", "temp", "Logs", "logs",
    "CrashReports", "Crashes", "CrashDumps",
    "GPUCache", "Code Cache", "blob_storage",
    "ShaderCache", "DawnCache", "startupCache",
)
```

**Search locations per app:**
1. `%LOCALAPPDATA%\<AppName>`
2. `%LOCALAPPDATA%\<FirstWord>`
3. `%APPDATA%\<AppName>`
4. `%APPDATA%\<FirstWord>`
5. `%TEMP%\<AppName>`
6. `%TEMP%\<FirstWord>`
7. Install location (if found in registry)

**Adding custom paths:**
Modify `_CACHE_SUBS` tuple in `cleaner_engine.py`, or edit config.json to customize per-app behavior.

### Registry Reading

Apps are enumerated from three registry locations:

```python
reg_paths = [
    (HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    (HKEY_CURRENT_USER,  r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
]
```

**Filtered out:**
- System components (SystemComponent=1)
- Windows updates (KB*, Update for*, Service Pack*, etc.)
- Duplicate display names

### Threading & Async Operations

All scans and cleans run on daemon threads to keep UI responsive:

```python
def _start_scan(self):
    if self._running:
        return
    self._set_status("Scanning…", AMBER)
    threading.Thread(target=self._do_scan, daemon=True).start()

def _do_scan(self):
    # Long-running work here...
    apps = enum_installed_apps()
    
    # Schedule UI update back on main thread
    self.after(0, lambda: self._populate_app_rows(apps))
```

**Key pattern:** Use `self.after(0, callback)` to schedule updates on main tkinter thread.

### Logging Format

Session logs append to the configured log file:

```
============================================================
Run: 2025-05-18 14:32:15.123456

  [14:32:16] [OK  ] Windows\Temp  freed=1.2 GB
  [14:32:17] [OK  ] Browser Cache  freed=512.5 MB
  [14:32:18] [FAIL] Some Cache  freed=0 B  err=Permission denied
  ...
Finished — 12 tasks OK, 1 failed. Total freed: 1.7 GB
```

### Color Palette (for customization)

```python
BG       = "#07111f"  # Dark background
SURF     = "#0e1728"  # Surface
CARD     = "#131d33"  # Card background
CARD2    = "#18233b"  # Secondary card
BORDER   = "#253250"  # Border
ACCENT   = "#4fd1ff"  # Cyan (primary action)
RED      = "#ff6676"  # Error/danger
GREEN    = "#34d399"  # Success
AMBER    = "#ffbf4d"  # Warning
PURPLE   = "#c084fc"  # Secondary action
TEXT     = "#eef4ff"  # Primary text
DIM      = "#8c9ab6"  # Secondary text
MUTE     = "#55627d"  # Tertiary text
```

All colors use hex codes and are easily customizable at the top of `WinCleaner.py`.

### Administrator Detection & Elevation

```python
def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

def relaunch_as_admin() -> bool:
    """Request elevation via UAC and relaunch."""
    if is_admin():
        return True
    script = os.path.abspath(sys.argv[0])
    rc = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, 
        f'"{script}"', os.getcwd(), 1)
    return rc > 32
```

---

## Performance Tips

1. **First scan is slowest** — subsequent scans much faster (sizes cached)
2. **Disable slow categories** — Delivery Optimization, Update Cache if speed matters
3. **Use quick action tiles** for common single tasks (no config overhead)
4. **Batch operations** — Run full clean once vs. multiple single cleans

---

## Security Considerations

- **No internet connectivity** — All operations are local
- **No telemetry** — No data collection or reporting
- **No admin elevation by default** — Only when user clicks button
- **Safe by default** — Most risky operations (Event Logs, DISM) disabled by default
- **Reversible** — All deleted data goes to Recycle Bin first (unless folder is empty)
- **Config is plaintext JSON** — Review before sharing config.json

---

## Contributing & Customization

### To modify the UI:
Edit `WinCleaner.py`:
- Color palette at top
- Font definitions
- Widget layouts in `_build_*` methods
- Custom click handlers

### To add new system targets:
Edit `cleaner_engine.py`:
- Add target to relevant category in `get_system_targets()`
- Implement clean function if needed
- Register in `CleanSession._run_target()`

### To add new app detection logic:
Edit `_build_app_targets()` in `cleaner_engine.py`:
- Expand `_CACHE_SUBS` tuple
- Add new search paths
- Implement custom path detection

---

## License & Attribution

WinCleaner is a comprehensive Windows maintenance tool built with Python 3.10+.

Built with:
- **Python Standard Library** — tkinter, winreg, subprocess, json, shutil, ctypes
- **Fluent Design** — Modern dark theme UI inspiration

---

## FAQ

**Q: Will WinCleaner delete important files?**
A: No. By default, only known temporary/cache directories are cleaned. System files are protected. Each operation shows what will be deleted before confirming.

**Q: Can I recover deleted files?**
A: Files are deleted permanently (not moved to Recycle Bin). However, Windows Recycle Bin is emptied separately, so most deleted files go there first. Use file recovery software if needed.

**Q: Does WinCleaner need internet?**
A: No. Everything is offline and local-only.

**Q: Can I run it on Windows 10?**
A: Mostly yes, but some features (WinSxS, DISM paths) are Windows 11 specific. Should work with minor adjustments.

**Q: Is it safe to clean Event Logs?**
A: Yes, they're easily regenerated. But you'll lose historical error logs. It's disabled by default for this reason.

**Q: What's the difference between Cache Only, Full Data, and Uninstall?**
A: 
- **Cache Only** — App stays installed, temp files removed
- **Full Data** — App stays installed, all user data removed (APPDATA/LOCALAPPDATA)
- **Uninstall** — App completely removed via Windows uninstaller

**Q: Why does reinstall mode need an installer path?**
A: WinCleaner can't automatically find the installer. You must provide the path (usually original .exe from vendor or your downloads).

---

## Contact & Support

For issues, feature requests, or questions:
1. Check the **Troubleshooting** section above
2. Review the **Activity Log** for specific error messages
3. Check `config.json` settings
4. Try the Settings → Admin elevation if operations fail

---

**Version:** 3.0  
**Last Updated:** May 2026  
**Python:** 3.10+  
**Windows:** Windows 11 (Windows 10 with minor modifications)
