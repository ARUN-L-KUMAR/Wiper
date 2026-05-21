# WinCleaner — Enhancement Roadmap

A comprehensive list of improvements, organized by priority and difficulty.

---

## 🔴 HIGH PRIORITY (Recommended for v3.1)

### 1. **Backup & Restore Functionality**
**Impact:** High  
**Difficulty:** Medium  
**Estimate:** 4-6 hours

Create snapshots before cleaning so users can restore if something breaks:

```python
# Add to cleaner_engine.py
class BackupSession:
    def __init__(self, backup_dir: str):
        self.backup_dir = backup_dir
        self.manifest = {}  # path -> original_size
    
    def backup_target(self, path: str) -> bool:
        """Copy folder to backup before deletion"""
        if os.path.isdir(path):
            backup_path = os.path.join(
                self.backup_dir,
                datetime.now().strftime("%Y%m%d_%H%M%S"),
                os.path.basename(path)
            )
            shutil.copytree(path, backup_path)
            return True
        return False
    
    def restore(self, backup_id: str, target_path: str) -> bool:
        """Restore from backup"""
        # Restore logic...
```

**UI Changes:**
- Add "Create Backup Before Clean" toggle in Settings
- Show backup location in Settings
- Add "Restore from Backup" option in Settings
- List available backups with dates and sizes

---

### 2. **Duplicate File Finder**
**Impact:** High  
**Difficulty:** Medium  
**Estimate:** 6-8 hours

Find and remove duplicate files by hash:

```python
# New module: duplicate_finder.py
import hashlib

class DuplicateFinder:
    def __init__(self, scan_paths: list):
        self.scan_paths = scan_paths
        self.hashes = {}  # hash -> [paths]
    
    def scan(self, log_cb: Callable) -> dict:
        """Return {hash: [path1, path2, ...]}"""
        for scan_path in self.scan_paths:
            for root, dirs, files in os.walk(scan_path):
                for file in files:
                    full_path = os.path.join(root, file)
                    file_hash = self._hash_file(full_path)
                    if file_hash not in self.hashes:
                        self.hashes[file_hash] = []
                    self.hashes[file_hash].append(full_path)
        
        # Return only duplicates (hash with >1 path)
        return {h: p for h, p in self.hashes.items() if len(p) > 1}
    
    def _hash_file(self, path: str, chunk_size: int = 8192) -> str:
        """MD5 hash of file contents"""
        md5 = hashlib.md5()
        try:
            with open(path, 'rb') as f:
                for chunk in iter(lambda: f.read(chunk_size), b''):
                    md5.update(chunk)
            return md5.hexdigest()
        except:
            return ""
```

**UI Changes:**
- New "Duplicates" tab in main window
- Show duplicate files grouped by hash
- Preview side-by-side comparison
- Select which copies to keep/delete
- Scan progress bar

---

### 3. **Startup Programs Optimizer**
**Impact:** High  
**Difficulty:** Low  
**Estimate:** 3-4 hours

Control which apps start at boot:

```python
# Add to cleaner_engine.py
def get_startup_programs() -> List[dict]:
    """Read startup programs from registry"""
    startup = []
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE, 
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
    ]
    
    for hive, path in reg_paths:
        try:
            key = winreg.OpenKey(hive, path)
            for i in range(winreg.QueryInfoKey(key)[1]):
                name, value, _ = winreg.EnumValue(key, i)
                startup.append({
                    "name": name,
                    "exe": value,
                    "enabled": True,
                    "hive": hive,
                    "path": path
                })
            winreg.CloseKey(key)
        except:
            pass
    
    return startup

def disable_startup_program(name: str, hive, path: str) -> bool:
    """Disable program from startup"""
    try:
        key = winreg.OpenKey(hive, path, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, name)
        winreg.CloseKey(key)
        return True
    except:
        return False
```

**UI Changes:**
- New "Startup" tab
- List all startup programs with exe paths
- Toggle enable/disable per program
- Show startup time impact estimate
- Estimated boot time savings

---

### 4. **Scheduled Cleaning (Task Scheduler Integration)**
**Impact:** High  
**Difficulty:** Medium  
**Estimate:** 4-5 hours

Automate cleanup runs on a schedule:

```python
# Add to cleaner_engine.py
def create_scheduled_task(task_name: str, config_path: str, 
                          schedule: str = "daily") -> bool:
    """Create Windows Task Scheduler task"""
    script = os.path.abspath(__file__)
    
    ps_cmd = f"""
    $action = New-ScheduledTaskAction -Execute 'python.exe' -Argument '"{script}"'
    $trigger = New-ScheduledTaskTrigger -Daily -At 2AM
    Register-ScheduledTask -TaskName '{task_name}' -Action $action -Trigger $trigger -RunLevel Highest
    """
    
    try:
        subprocess.run(["powershell", "-Command", ps_cmd], 
                       capture_output=True, timeout=30)
        return True
    except:
        return False

def list_scheduled_tasks() -> List[dict]:
    """List WinCleaner scheduled tasks"""
    # Parse Task Scheduler XML...
```

**UI Changes:**
- New "Automation" panel in Settings
- Create scheduled task with frequency picker
- Show active scheduled tasks
- View task history logs
- Enable/disable scheduled tasks

---

## 🟡 MEDIUM PRIORITY (v3.2)

### 5. **Better System Integration**
**Difficulty:** Low  
**Estimate:** 2-3 hours

- Add to Windows Context Menu (right-click)
- System tray icon with quick access
- Windows notification after scheduled cleanup
- Registry cleanup (detect broken entries)

```python
def add_to_context_menu():
    """Add 'Clean with WinCleaner' to right-click menu"""
    script = os.path.abspath(sys.argv[0])
    try:
        key = winreg.CreateKey(
            winreg.HKEY_CLASSES_ROOT,
            r"Folder\shell\WinCleaner")
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Clean with WinCleaner")
        
        cmd_key = winreg.CreateKey(key, "command")
        winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, 
                         f'python "{script}" "%1"')
    except:
        pass
```

---

### 6. **Enhanced Logging & Reports**
**Difficulty:** Low  
**Estimate:** 2-3 hours

Generate HTML/PDF cleanup reports:

```python
def generate_html_report(session: CleanSession) -> str:
    """Generate beautiful HTML report of cleanup"""
    html = f"""
    <html>
    <head>
        <title>WinCleaner Report</title>
        <style>
            body {{ font-family: Arial; background: #f5f5f5; }}
            .header {{ background: #4fd1ff; color: white; padding: 20px; }}
            .stat {{ display: inline-block; margin: 10px; }}
            .result {{ margin: 10px 0; padding: 10px; background: white; }}
            .ok {{ border-left: 4px solid #34d399; }}
            .error {{ border-left: 4px solid #ff6676; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>WinCleaner Report</h1>
            <p>Generated: {datetime.now()}</p>
        </div>
        <div class="stats">
            <div class="stat">Total Freed: <strong>{fmt_size(session.total_freed)}</strong></div>
            <div class="stat">Tasks: <strong>{len(session.results)}</strong></div>
        </div>
        <h2>Results</h2>
        {chr(10).join(f'<div class="result {\"ok\" if r.success else \"error\"}">' +
                      f'{r.label}: {fmt_size(r.freed_bytes)}</div>' 
                      for r in session.results)}
    </body>
    </html>
    """
    return html
```

---

### 7. **Real-Time System Monitoring**
**Difficulty:** Medium  
**Estimate:** 4-5 hours

Show live disk/RAM/CPU usage:

```python
# Add to WinCleaner.py
def _build_monitor_page(self, page):
    """Real-time system stats dashboard"""
    # Use psutil to show:
    # - Disk usage per partition
    # - RAM usage graph
    # - CPU usage
    # - Network usage
    # - Update sizes in real-time
```

Add live charts showing:
- Disk space before/after cleaning
- RAM freed over time
- CPU load during operations

---

### 8. **Multi-Language Support**
**Difficulty:** Medium  
**Estimate:** 3-4 hours

Support Spanish, German, French, Japanese, Chinese:

```python
STRINGS = {
    "en": {
        "Dashboard": "Dashboard",
        "System": "System Cleaner",
        "Apps": "Applications",
    },
    "es": {
        "Dashboard": "Panel de Control",
        "System": "Limpiador del Sistema",
        "Apps": "Aplicaciones",
    },
    # ... more languages
}
```

---

## 🟢 LOW PRIORITY (Nice-to-Have)

### 9. **Comparison Feature**
**Difficulty:** Low  
Show before/after stats with graphs

### 10. **Whitelist Management**
**Difficulty:** Low  
Let users exclude specific paths from cleaning

### 11. **Theme Customization**
**Difficulty:** Low  
Allow custom color themes and save preferences

### 12. **Portable Version**
**Difficulty:** Medium  
Create standalone .exe with no Python required (PyInstaller)

### 13. **Cloud Sync**
**Difficulty:** Hard  
Sync settings across multiple machines

### 14. **Command-Line Interface**
**Difficulty:** Medium  
Add CLI mode for headless/automation:
```bash
WinCleaner.py --clean-system --disable-event-logs --headless
```

---

## 🎯 IMPLEMENTATION ROADMAP

### Phase 1 (v3.1) — Stability & Safety
```
✓ Backup & Restore
✓ Duplicate File Finder
✓ Startup Optimizer
✓ Scheduled Tasks
```
**Timeline:** 2-3 weeks

### Phase 2 (v3.2) — Integration & Reporting
```
✓ Context Menu Integration
✓ Enhanced Logging (HTML reports)
✓ Real-Time Monitoring
✓ Multi-Language
```
**Timeline:** 2-3 weeks

### Phase 3 (v3.3) — Advanced Features
```
✓ CLI mode
✓ Cloud sync
✓ Comparison charts
✓ Theme engine
```
**Timeline:** 3-4 weeks

---

## Quick Wins (1-2 hours each)

1. **Add app uninstall confirmation dialog** — Show exact sizes that will be deleted
2. **Improve error messages** — Show exact permission/access errors to user
3. **Add system info in dashboard** — Show available disk space, RAM, OS version
4. **Progress bars for long operations** — Show scan/clean progress percentage
5. **Keyboard shortcuts** — Ctrl+R to refresh, Ctrl+Shift+D to clean, etc.
6. **Drag & drop installer path** — Let users drag .exe onto path field
7. **Recent clean summaries** — Show last 5 cleans with freed amounts
8. **CPU/Memory usage indicator** — Show WinCleaner resource usage
9. **Rollback last clean** — Undo last cleaning operation
10. **Export settings** — Share config between machines

---

## Technical Debt to Address

### Code Quality
- [ ] Add type hints to all functions
- [ ] Add docstrings to all classes
- [ ] Add unit tests
- [ ] Split WinCleaner.py into modules (UI gets too large)

### Performance
- [ ] Cache folder sizes between scans
- [ ] Parallel folder size scanning
- [ ] Lazy-load app details
- [ ] Optimize registry reading

### Security
- [ ] Add checksum verification for critical files
- [ ] Add undo/rollback functionality
- [ ] Better error recovery
- [ ] Validate all user inputs

---

## User Feedback Integration

**Suggested improvements based on typical user needs:**

1. **Prevent accidental deletion** — Add confirmation even after warnings
2. **Show what will be deleted** — Preview before confirming clean
3. **Faster scanning** — Parallel processing for multiple categories
4. **Mobile notifications** — Notify when cleanup finishes
5. **Customizable safety levels** — "Conservative" vs "Aggressive" modes
6. **App-specific knowledge base** — Why each app creates caches
7. **Troubleshooting guide** — Help if app stops working after clean
8. **Community reports** — Show how many MB other users freed from same app

---

## Estimated Effort Summary

| Feature | Difficulty | Hours | Priority |
|---------|-----------|-------|----------|
| Backup & Restore | Medium | 5 | HIGH |
| Duplicate Finder | Medium | 7 | HIGH |
| Startup Optimizer | Low | 3.5 | HIGH |
| Scheduled Tasks | Medium | 4.5 | HIGH |
| Context Menu | Low | 2.5 | MEDIUM |
| HTML Reports | Low | 2.5 | MEDIUM |
| Real-time Monitor | Medium | 4.5 | MEDIUM |
| Multi-Language | Medium | 3.5 | MEDIUM |
| CLI Mode | Medium | 4 | LOW |
| Cloud Sync | Hard | 12 | LOW |

**Total for all features:** ~50 hours (1-2 weeks of full-time development)

---

## Recommendation for Next Steps

### If you have 4-6 hours:
1. Add Backup & Restore
2. Add Progress indicators
3. Improve error messages

### If you have 1-2 weeks:
1. Complete Phase 1 (Backup, Duplicates, Startup, Scheduled)
2. Add quick wins (5-10 items)
3. Test thoroughly

### If you have 3-4 weeks:
Complete Phase 1 + Phase 2 + most quick wins

---

## Questions to Consider

1. **Who is your target user?** (Casual user vs. Power user vs. IT Admin)
2. **What's your update frequency?** (Monthly? Quarterly? As-needed?)
3. **Do you want external contributions?** (Open source on GitHub?)
4. **What's your monetization strategy?** (Free? Pro version? Enterprise?)
5. **Should it work offline?** (Currently yes, keep it that way?)

---

**Last Updated:** May 18, 2026  
**Version:** Enhancement Roadmap v1.0
