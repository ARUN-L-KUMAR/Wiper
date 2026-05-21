"""
WinCleaner.py  —  Windows 11 System Cleaner  |  Full Control-Panel UI
Run:  python WinCleaner.py
      (Right-click → Run as Administrator for full access)

Requirements: Python 3.10+  (tkinter is built-in on Windows)
Optional:     pip install psutil
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import os
import sys
import datetime
import ctypes
import subprocess
import shutil
import json

# ── Import engine ─────────────────────────────────────────────────────────────
try:
    from cleaner_engine import (
        AppEntry, CleanTarget, CleanResult, CleanSession,
        enum_installed_apps, get_system_targets,
        scan_system_sizes, folder_size,
        load_config, save_config, fmt_size,
        CONFIG_PATH, DEFAULT_CONFIG,
        BACKUP_ENABLED, BACKUP_DIR,
    )
except ImportError:
    try:
        from app.cleaner_engine import (
            AppEntry, CleanTarget, CleanResult, CleanSession,
            enum_installed_apps, get_system_targets,
            scan_system_sizes, folder_size,
            load_config, save_config, fmt_size,
                CONFIG_PATH, DEFAULT_CONFIG,
                BACKUP_ENABLED, BACKUP_DIR,
        )
    except ImportError as exc:
        import tkinter.messagebox as _mb
        _mb.showerror("Missing file",
                      f"cleaner_engine.py not found in the same folder.\n\n{exc}")
        sys.exit(1)

from wincleaner_theme import (
    ACCENT, AMBER, BG, BORDER, CARD, CARD2, DIM, F, FB, FBIG, FH, FM, FSM,
    FXSM, GREEN, MUTE, PURPLE, RED, SURF, TEXT, is_admin, relaunch_as_admin,
)
from wincleaner_components import (
    AccentStrip, AppRow, Badge, CardFrame, FlatBtn, LogPane, ScrollFrame,
    SectionTitle, StatCard, SysCatRow, Toggle,
)
import wincleaner_pages as page_mod

# ── Main application window ───────────────────────────────────────────────────

class WinCleaner(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("WinCleaner — Windows 11 System Cleaner")
        self.geometry("1360x860")
        self.minsize(1160, 760)
        self.configure(bg=BG)

        self._cfg:        dict         = load_config(CONFIG_PATH)
        self._apps:       list         = []
        self._app_rows:   list         = []
        self._sys_rows:   list         = []
        self._running:    bool         = False
        self._scan_done:  bool         = False
        self._total_freed: int         = 0
        self._current_page: str        = "dashboard"
        self._history_path = os.path.join(os.path.dirname(CONFIG_PATH), "history.json")
        self._progress_max = 0
        self._progress_val = 0
        self._log_visible = False
        # Apply config-set backup settings to engine at startup
        try:
            import cleaner_engine as _eng
            _eng.BACKUP_ENABLED = self._cfg.get("backup_enabled", False)
            _eng.BACKUP_DIR = self._cfg.get("backup_dir", _eng.BACKUP_DIR)
        except Exception:
            pass

        self._setup_theme()
        self._build_ui()
        self._load_history()
        # Keyboard shortcuts
        try:
            self.bind_all("<Control-r>", lambda _e: self._start_scan())
            self.bind_all("<Control-Shift-C>", lambda _e: self._start_clean())
            self.bind_all("<Control-p>", lambda _e: self._preview_all())
            self.bind_all("<Control-l>", lambda _e: self._toggle_log())
        except Exception:
            pass
        self._set_status("Ready — click  Scan  to detect system junk.", AMBER)

        if not is_admin():
            self._log.log(
                "⚠  Not running as Administrator — Event Logs, WinSxS, "
                "and Prefetch cleaners need elevated rights.", "warn")
            self._log.log(
                "   Right-click WinCleaner.py → Run as Administrator.", "warn")

        # Auto-scan after window appears
        self.after(500, self._start_scan)

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _setup_theme(self):
        try:
            style = ttk.Style(self)
            style.theme_use("clam")
            style.configure("Vertical.TScrollbar", gripcount=0,
                            background=BORDER, troughcolor=SURF,
                            bordercolor=SURF, arrowcolor=TEXT,
                            lightcolor=SURF, darkcolor=SURF,
                            relief="flat")
        except Exception:
            pass

    def _build_ui(self):
        self._build_topbar()
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self._build_sidebar(body)
        self._content = tk.Frame(body, bg=BG)
        self._content.pack(side="left", fill="both", expand=True)
        self._log = LogPane(body, width=290)
        if self._log_visible:
            self._log.pack(side="right", fill="y")
        self._build_all_pages()
        self._show_page("dashboard")

    def _build_topbar(self):
        bar = tk.Frame(self, bg=SURF, height=76)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        left = tk.Frame(bar, bg=SURF)
        left.pack(side="left", padx=22, pady=14)
        tk.Label(left, text="WinCleaner", bg=SURF, fg=ACCENT,
                 font=("Segoe UI", 18, "bold")).pack(anchor="w")
        tk.Label(left, text="Windows 11 system cleaner and app maintenance console",
                 bg=SURF, fg=DIM, font=FSM).pack(anchor="w", pady=(1, 0))

        right = tk.Frame(bar, bg=SURF)
        right.pack(side="right", padx=18, pady=16)
        admin_txt = "Administrator" if is_admin() else "Standard user"
        admin_col = GREEN if is_admin() else AMBER
        Badge(right, admin_txt, fg=admin_col, bg=CARD2).pack(side="right", padx=(8, 0))
        self._status_lbl = Badge(right, "Ready", fg=AMBER, bg=CARD)
        self._status_lbl.pack(side="right")

        # Activity Log toggle
        self._log_toggle_btn = FlatBtn(
            right,
            "Show Log" if not self._log_visible else "Hide Log",
            lambda: self._toggle_log(),
            bg=CARD, fg=TEXT, px=8, py=6)

        # Progress bar (hidden when idle)
        self._progress = ttk.Progressbar(bar, orient="horizontal", mode="determinate", length=240)
        self._progress.pack(side="right", padx=(10, 8))
        self._progress.pack_forget()

        tk.Frame(bar, bg=BORDER, height=1).pack(side="bottom", fill="x")

    def _build_sidebar(self, parent):
        sb = tk.Frame(parent, bg=SURF, width=230)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)

        card = CardFrame(sb, bg=CARD)
        card.pack(fill="x", padx=14, pady=(16, 12))
        tk.Label(card, text="Quick controls", bg=CARD, fg=TEXT,
                 font=FB).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(card, text="Use these actions for fast scans and cleanups.",
                 bg=CARD, fg=DIM, font=FSM, wraplength=180, justify="left").pack(
                     anchor="w", padx=14, pady=(0, 12))

        nav = [
            ("🏠  Dashboard", "dashboard"),
            ("🖥  System",    "system"),
            ("📦  Apps",      "apps"),
            ("⚙  Settings",  "settings"),
        ]
        self._nav_btns: dict = {}
        for label, key in nav:
            item = tk.Frame(sb, bg=SURF, cursor="hand2")
            item.pack(fill="x", padx=14, pady=4)
            inner = CardFrame(item, bg=CARD if self._current_page == key else SURF,
                              border=ACCENT if self._current_page == key else BORDER)
            inner.pack(fill="x")
            accent = tk.Frame(inner, bg=ACCENT if self._current_page == key else SURF,
                              width=4)
            accent.pack(side="left", fill="y")
            body = tk.Frame(inner, bg=CARD if self._current_page == key else SURF)
            body.pack(side="left", fill="both", expand=True)
            tk.Label(body, text=label, bg=body["bg"], fg=TEXT if self._current_page == key else DIM,
                     font=FB, anchor="w").pack(anchor="w", padx=12, pady=(10, 2))
            tk.Label(body, text={"dashboard": "Overview and quick actions",
                                 "system": "Windows cleanup targets",
                                 "apps": "Installed applications",
                                 "settings": "Log and preferences"}[key],
                     bg=body["bg"], fg=DIM, font=FSM, anchor="w").pack(anchor="w", padx=12, pady=(0, 10))

            def _bind_nav(widget):
                widget.bind("<Button-1>", lambda _e, k=key: self._show_page(k))
                widget.bind("<Enter>", lambda _e, w=inner: self._nav_hover(w, True))
                widget.bind("<Leave>", lambda _e, w=inner, k=key: self._nav_hover(w, self._current_page == k))

            for widget in (item, inner, accent, body, *body.winfo_children()):
                _bind_nav(widget)
            self._nav_btns[key] = (inner, accent, body)

        tk.Frame(sb, bg=BORDER, height=1).pack(fill="x", padx=10, pady=6)

        FlatBtn(sb, "▶  Run Clean",  self._start_clean,
                bg=ACCENT, fg=BG, px=12, py=9).pack(fill="x", padx=12, pady=4)
        FlatBtn(sb, "🔍  Scan",      self._start_scan,
            bg=CARD,  fg=TEXT, px=12, py=7).pack(fill="x", padx=12, pady=2)
        FlatBtn(sb, "🔎  Preview Selected", self._preview_all,
            bg=CARD2, fg=TEXT, px=12, py=7).pack(fill="x", padx=12, pady=2)

        tk.Frame(sb, bg=BORDER, height=1).pack(fill="x", padx=10, pady=6)

        self._sb_freed = tk.Label(sb, text="0 B freed", bg=SURF,
                                  fg=GREEN, font=FSM)
        self._sb_freed.pack(pady=4)
        tk.Label(sb, text="this session", bg=SURF, fg=MUTE, font=FXSM).pack()

    def _nav_hover(self, inner, active: bool):
        bg = CARD if active else SURF
        fg = TEXT if active else DIM
        border = ACCENT if active else BORDER
        try:
            inner.config(bg=bg, highlightbackground=border)
            for child in inner.winfo_children():
                child.config(bg=bg)
                for grand in child.winfo_children():
                    grand.config(bg=bg, fg=fg if isinstance(grand, tk.Label) else grand["bg"])
                    if isinstance(grand, tk.Label):
                        grand.config(fg=fg)
        except Exception:
            pass

    # ── Pages ─────────────────────────────────────────────────────────────────

    # ── History helpers ───────────────────────────────────────────────────
    def _load_history(self):
        try:
            if os.path.isfile(self._history_path):
                with open(self._history_path, 'r', encoding='utf-8') as fh:
                    self._history = json.load(fh)
            else:
                self._history = []
        except Exception:
            self._history = []

        # If dashboard built, update UI
        try:
            if hasattr(self, '_history_frame'):
                for w in self._history_frame.winfo_children():
                    w.destroy()
                tk.Label(self._history_frame, text="Recent Cleans", bg=CARD, fg=TEXT, font=FB).pack(anchor='w', padx=12, pady=(10,4))
                for item in self._history[:5]:
                    tk.Label(self._history_frame, text=f"{item.get('time')} — {item.get('summary')}",
                             bg=CARD, fg=DIM, font=FSM, anchor='w', justify='left').pack(fill='x', padx=12, pady=2)
        except Exception:
            pass

    def _append_history(self, summary: str):
        entry = {"time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 "summary": summary}
        try:
            hist = []
            if os.path.isfile(self._history_path):
                with open(self._history_path, 'r', encoding='utf-8') as fh:
                    hist = json.load(fh)
        except Exception:
            hist = []
        hist.insert(0, entry)
        hist = hist[:5]
        try:
            os.makedirs(os.path.dirname(self._history_path), exist_ok=True)
            with open(self._history_path, 'w', encoding='utf-8') as fh:
                json.dump(hist, fh, indent=2)
        except Exception:
            pass
        self._history = hist
        try:
            self._load_history()
        except Exception:
            pass

    # ── Progress helpers ─────────────────────────────────────────────────
    def _show_progress(self, maximum: int = 0, mode: str = "determinate"):
        try:
            if mode == "indeterminate":
                self._progress.config(mode="indeterminate")
                self._progress.start(10)
            else:
                self._progress.config(mode="determinate", maximum=maximum)
                self._progress['value'] = 0
            self._progress.pack(side="right", padx=(10, 8))
            self.update_idletasks()
        except Exception:
            pass

    def _advance_progress(self, step: int = 1):
        try:
            if self._progress['mode'] == 'determinate':
                self._progress['value'] = min(self._progress['maximum'], self._progress['value'] + step)
            self.update_idletasks()
        except Exception:
            pass

    def _hide_progress(self):
        try:
            if self._progress['mode'] == 'indeterminate':
                self._progress.stop()
            self._progress.pack_forget()
            self.update_idletasks()
        except Exception:
            pass

    def _preview_all(self):
        """Show a preview window listing all paths that would be deleted."""
        out = []
        # System targets
        sys_tgts = get_system_targets()
        for cat, enabled in self._cfg.get('system', {}).items():
            if not enabled:
                continue
            tlist = sys_tgts.get(cat, [])
            if not tlist:
                continue
            out.append(f"-- {cat} --")
            for t in tlist:
                if t.path:
                    out.append(f"{t.label}: {t.path}  ({fmt_size(t.size_bytes)})")
                else:
                    out.append(f"{t.label}: [action]")

        # App targets
        out.append("\n-- App targets --")
        for row in self._app_rows:
            override = row.get_override()
            a = row.app
            if override.get('do_cache') and a.targets:
                out.append(f"App: {a.display_name} (cache)")
                for t in a.targets:
                    out.append(f"  {t.label}: {t.path} ({fmt_size(t.size_bytes)})")
            if override.get('do_data'):
                out.append(f"App: {a.display_name} (full data) -> {a.display_name} in APPDATA/LOCALAPPDATA")
            if override.get('do_uninstall'):
                out.append(f"App: {a.display_name} (uninstall)")

        # Show modal
        top = tk.Toplevel(self)
        top.title("Preview — Items to be deleted")
        top.geometry("760x520")
        txt = tk.Text(top, bg=SURF, fg=TEXT, font=FM)
        txt.pack(fill='both', expand=True, padx=8, pady=8)
        txt.insert('1.0', '\n'.join(out))
        txt.config(state='disabled')
        btn = FlatBtn(top, "Close", top.destroy, bg=ACCENT, fg=BG)
        btn.pack(pady=8)

    def _populate_system_rows(self, sys_targets: dict):
        for w in self._sys_scroll.inner.winfo_children():
            w.destroy()
        self._sys_rows = []
        for cat, targets in sys_targets.items():
            if not targets:
                continue
            enabled = self._cfg["system"].get(cat, True)
            row = SysCatRow(self._sys_scroll.inner, cat, targets, enabled,
                            on_change=self._on_sys_toggle)
            row.pack(fill="x", pady=4)
            self._sys_scroll.register_mousewheel(row)
            self._sys_rows.append(row)

    def _on_sys_toggle(self, cat: str, val: bool):
        self._cfg["system"][cat] = val

    def _sys_all(self):
        for r in self._sys_rows:
            r._var.set(True)
            self._cfg["system"][r.category] = True

    def _sys_none(self):
        for r in self._sys_rows:
            r._var.set(False)
            self._cfg["system"][r.category] = False

    def _populate_app_rows(self, apps: list):
        self._app_loading.pack_forget()
        for w in self._app_scroll.inner.winfo_children():
            w.destroy()
        self._app_rows = []
        for app in apps:
            override = self._cfg["app_overrides"].get(app.name, {})
            row = AppRow(self._app_scroll.inner, app, override,
                         on_change=self._on_app_change)
            row.pack(fill="x", pady=3)
            self._app_scroll.register_mousewheel(row)
            self._app_rows.append(row)
        self._sc_apps.set(len(apps))

    def _filter_apps(self):
        q   = self._search.get().lower()
        flt = self._flt.get()
        for row in self._app_rows:
            a     = row.app
            match = (q in a.display_name.lower() or q in a.publisher.lower())
            fmatch = (flt == "all"
                      or (flt == "cache"  and len(a.targets) > 0)
                      or (flt == "large"  and a.size_mb > 100))
            if match and fmatch:
                row.pack(fill="x", pady=3)
            else:
                row.pack_forget()

    def _on_app_change(self, app: AppEntry):
        for row in self._app_rows:
            if row.app.name == app.name:
                self._cfg["app_overrides"][app.name] = row.get_override()
                break

    def _apply_select_all(self, field: str, value: bool):
        """Apply a boolean value for a given override field to all app rows."""
        # field is one of: do_cache, do_data, do_uninstall, do_reinstall
        for row in getattr(self, '_app_rows', []):
            try:
                if field == 'do_cache':
                    row._do_cache.set(bool(value))
                elif field == 'do_data':
                    row._do_data.set(bool(value))
                elif field == 'do_uninstall':
                    row._do_uninstall.set(bool(value))
                elif field == 'do_reinstall':
                    row._do_reinstall.set(bool(value))
                # persist override
                self._on_app_change(row.app)
            except Exception:
                pass

    def _browse_log(self):
        p = filedialog.asksaveasfilename(
            defaultextension=".log",
            filetypes=[("Log files", "*.log"), ("Text files", "*.txt")])
        if p:
            self._log_path.set(p)

    def _save_settings(self):
        self._cfg["log_path"] = self._log_path.get()
        self._cfg["backup_enabled"] = bool(self._backup_var.get())
        self._cfg["backup_dir"] = self._backup_dir.get()
        # apply to engine globals
        try:
            import cleaner_engine as _eng
            _eng.BACKUP_ENABLED = bool(self._backup_var.get())
            _eng.BACKUP_DIR = self._backup_dir.get()
        except Exception:
            pass
        save_config(self._cfg, CONFIG_PATH)
        self._set_status("Settings saved.", GREEN)
        self._log.log("Settings saved.", "ok")

    def _choose_backup_dir(self):
        d = filedialog.askdirectory()
        if d:
            self._backup_dir.set(d)

    def _toggle_log(self):
        """Show or hide the Activity Log pane and update the toggle button text."""
        try:
            if getattr(self, '_log_visible', True):
                try:
                    self._log.pack_forget()
                except Exception:
                    pass
                self._log_visible = False
                try:
                    self._log_toggle_btn.config(text="Show Log")
                except Exception:
                    pass
            else:
                try:
                    self._log.pack(side="right", fill="y")
                except Exception:
                    pass
                self._log_visible = True
                try:
                    self._log_toggle_btn.config(text="Hide Log")
                except Exception:
                    pass
        except Exception:
            pass

    def _create_shortcut(self):
        """Create a desktop shortcut to launch WinCleaner using pythonw."""
        try:
            desktop = os.path.join(os.environ.get('USERPROFILE', ''), 'Desktop')
            target = sys.executable
            script = os.path.abspath(sys.argv[0])
            lnk = os.path.join(desktop, 'WinCleaner.lnk')
            # Use PowerShell COM object to create the shortcut (more reliable)
            ps = (
                "$WshShell = New-Object -ComObject WScript.Shell; "
                f"$Shortcut = $WshShell.CreateShortcut('{lnk}'); "
                f"$Shortcut.TargetPath = '{target}'; "
                f"$Shortcut.Arguments = '\"{script}\"'; "
                f"$Shortcut.WorkingDirectory = '{os.path.dirname(script)}'; "
                "$Shortcut.WindowStyle = 1; $Shortcut.Save();"
            )
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=15)
            # Log PowerShell output for debugging
            try:
                self._log.log(f"CreateShortcut stdout: {r.stdout}", "info")
                if r.stderr:
                    self._log.log(f"CreateShortcut stderr: {r.stderr}", "warn")
            except Exception:
                pass
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip() or "PowerShell error creating shortcut")
            if os.path.isfile(lnk):
                messagebox.showinfo('Shortcut', f'Desktop shortcut created: {lnk}')
            else:
                raise RuntimeError('Shortcut file not found after creation')
        except Exception as exc:
            messagebox.showwarning('Shortcut', f'Could not create shortcut: {exc}')

    def _restore_last_backup(self):
        """Restore files from the most recent backup manifest."""
        try:
            bd = self._cfg.get('backup_dir', BACKUP_DIR)
            if not os.path.isdir(bd):
                messagebox.showinfo('Restore', 'No backups found.')
                return
            # find latest backup folder (sorted by name)
            subs = [os.path.join(bd, d) for d in os.listdir(bd) if os.path.isdir(os.path.join(bd,d))]
            if not subs:
                messagebox.showinfo('Restore', 'No backups found.')
                return
            latest = sorted(subs)[-1]
            mf = os.path.join(latest, 'manifest.json')
            if not os.path.isfile(mf):
                messagebox.showinfo('Restore', 'No manifest found for latest backup.')
                return
            with open(mf, 'r', encoding='utf-8') as fh:
                manifest = json.load(fh)
            # Ask for confirmation
            if not messagebox.askyesno('Restore', f'Restore {len(manifest)} folders from backup {os.path.basename(latest)}?'):
                return
            # Copy each backup dest back to original path
            for bpath, orig in manifest.items():
                try:
                    if os.path.exists(orig):
                        # remove current folder contents
                        shutil.rmtree(orig, ignore_errors=True)
                    shutil.copytree(bpath, orig)
                except Exception as exc:
                    self._log.log(f'Failed to restore {orig}: {exc}', 'error')
            messagebox.showinfo('Restore', 'Restore completed (check Activity Log for details).')
        except Exception as exc:
            messagebox.showwarning('Restore', f'Could not restore backup: {exc}')

    def _request_admin(self):
        if is_admin():
            self._set_status("Already running with administrator rights.", GREEN)
            self._log.log("Administrator rights are already active.", "ok")
            return
        if relaunch_as_admin():
            self._set_status("Launching elevated session…", AMBER)
            self._log.log("Requested an elevated relaunch through UAC.", "info")

    # ── Scan ──────────────────────────────────────────────────────────────────

    def _start_scan(self):
        if self._running:
            return
        self._set_status("Scanning…", AMBER)
        self._log.log("Starting system scan…", "info")
        threading.Thread(target=self._do_scan, daemon=True).start()

    def _do_scan(self):
        # 1 — apps
        self._log.log("Reading installed apps from registry…", "info")
        apps = enum_installed_apps()
        self._apps = apps
        self.after(0, lambda: self._populate_app_rows(apps))
        self._log.log(f"Found {len(apps)} installed applications.", "ok")

        # 2 — system targets + sizes
        self._log.log("Scanning system cache paths…", "info")
        sys_tgts = get_system_targets()
        # Count how many targets will be scanned to drive the progress bar
        total_targets = sum(1 for tlist in sys_tgts.values() for t in tlist if t.path and os.path.isdir(t.path))
        self.after(0, lambda: self._show_progress(total_targets, mode='determinate'))

        def _scan_log(m, l):
            # called from scan_system_sizes; forward to UI and advance progress
            self.after(0, lambda: self._log.log(m, l))
            # advance progress when a target size line is reported
            if m.strip().startswith(""):
                try:
                    self.after(0, lambda: self._advance_progress(1))
                except Exception:
                    pass

        scan_system_sizes(sys_tgts, log_cb=_scan_log)
        self.after(0, lambda: self._hide_progress())
        self.after(0, lambda: self._populate_system_rows(sys_tgts))

        total_sys = sum(
            t.size_bytes
            for tlist in sys_tgts.values()
            for t in tlist)
        self.after(0, lambda: self._sc_sys.set(fmt_size(total_sys)))
        self._scan_done = True
        self.after(0, lambda: self._set_status(
            "Scan complete — ready to clean.", GREEN))
        self._log.log("Scan complete.", "ok")

    # ── Clean runners ─────────────────────────────────────────────────────────

    def _assert_ready(self) -> bool:
        if self._running:
            self._log.log("A clean is already running.", "warn")
            return False
        if not self._scan_done:
            messagebox.showinfo("Scan first",
                                "Please wait for the scan to finish first.")
            return False
        return True

    # ── Risky-action confirmation helpers ─────────────────────────────────
    def _collect_risky_items(self) -> list:
        """Return a list of risky actions (label, reason) based on current selections."""
        risky = []
        # System categories that are potentially destructive
        RISKY_SYSTEM = {
            "Event Logs": "Clearing event logs will permanently remove system and application logs used for troubleshooting.",
            "Windows Update Cache": "WinSxS / DISM component cleanup may remove old components and is irreversible — updates may need re-download.",
            "Font Cache": "Removing font cache may affect font rendering until the cache is rebuilt.",
            "Crash Dumps": "Crash dump files are removed; useful for debugging application crashes.",
            "Recycle Bin": "Emptying the Recycle Bin permanently deletes files that could otherwise be restored.",
        }
        for cat, enabled in self._cfg.get("system", {}).items():
            if enabled and cat in RISKY_SYSTEM:
                risky.append((cat, RISKY_SYSTEM[cat]))

        # Per-app risky choices
        for row in getattr(self, '_app_rows', []):
            a = row.app
            o = row.get_override()
            if o.get('do_uninstall'):
                risky.append((f"Uninstall: {a.display_name}", "This will remove the application from the system and may delete related data."))
            if o.get('do_data'):
                risky.append((f"Full Data: {a.display_name}", "This will delete the application's user data under %APPDATA% and %LOCALAPPDATA% — personal data may be lost."))
        return risky

    def _confirm_risky_actions(self) -> bool:
        items = self._collect_risky_items()
        if not items:
            return True

        top = tk.Toplevel(self)
        top.title("Confirm Destructive Actions")
        top.geometry("720x420")
        tk.Label(top, text="The following potentially destructive actions are queued:", bg=BG, fg=TEXT, font=FB).pack(anchor='w', padx=12, pady=(12,6))
        frm = tk.Frame(top, bg=SURF)
        frm.pack(fill='both', expand=True, padx=12, pady=(0,8))
        txt = tk.Text(frm, bg=SURF, fg=TEXT, font=FM, wrap='word')
        sb = ttk.Scrollbar(frm, orient='vertical', command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        for label, reason in items:
            txt.insert('end', f"{label}\n  {reason}\n\n")
        txt.config(state='disabled')

        chk_var = tk.BooleanVar(value=False)
        chk = tk.Checkbutton(top, text="I understand these actions are permanent and may delete important data.", variable=chk_var, bg=BG, fg=TEXT, wraplength=680, anchor='w')
        chk.pack(anchor='w', padx=12, pady=(4,8))

        res = {'ok': False}

        def _on_proceed():
            if not chk_var.get():
                messagebox.showwarning('Confirm', 'Please acknowledge the warning to proceed.')
                return
            res['ok'] = True
            top.destroy()

        btn_frame = tk.Frame(top, bg=BG)
        btn_frame.pack(fill='x', padx=12, pady=8)
        FlatBtn(btn_frame, "Proceed", _on_proceed, bg=RED, fg=BG).pack(side='right', padx=(0,8))
        FlatBtn(btn_frame, "Cancel", top.destroy, bg=CARD2, fg=TEXT).pack(side='right', padx=(0,8))

        top.transient(self)
        top.grab_set()
        self.wait_window(top)
        return res['ok']

    def _start_clean(self):
        if not self._assert_ready():
            return
        # Confirm risky actions with detailed explanation
        if not self._confirm_risky_actions():
            return
        if not messagebox.askyesno(
                "Confirm",
                "Run ALL selected system cleaners AND per-app cleaners?\n\n"
                "Selected data will be permanently deleted."):
            return
        threading.Thread(target=self._do_full_clean, daemon=True).start()

    def _run_system(self):
        if not self._assert_ready():
            return
        if not self._confirm_risky_actions():
            return
        threading.Thread(target=self._do_system_clean, daemon=True).start()

    def _run_apps(self):
        if not self._assert_ready():
            return
        if not self._confirm_risky_actions():
            return
        threading.Thread(target=self._do_app_clean, daemon=True).start()

    def _do_full_clean(self):
        self._do_system_clean()
        self._do_app_clean()

    def _do_system_clean(self):
        self._running = True
        self._set_status("Cleaning system…", AMBER)
        self.after(0, lambda: self._show_progress(0, mode='indeterminate'))
        sess = CleanSession(
            lambda m, l: self.after(0, lambda: self._log.log(m, l)))
        sess.clean_system(self._cfg["system"])
        self._finish(sess)
        self.after(0, lambda: self._hide_progress())

    def _do_app_clean(self):
        self._running = True
        self._set_status("Cleaning apps…", AMBER)
        self.after(0, lambda: self._show_progress(0, mode='indeterminate'))
        sess = CleanSession(
            lambda m, l: self.after(0, lambda: self._log.log(m, l)))
        for row in self._app_rows:
            row.apply_to_app()
            a = row.app
            if a.do_cache or a.do_data or a.do_uninstall:
                sess.clean_app(a)
        self._finish(sess)
        self.after(0, lambda: self._hide_progress())

    def _finish(self, sess: CleanSession):
        self._running      = False
        self._total_freed += sess.total_freed
        summary = sess.summary()
        self.after(0, lambda: self._log.log(
            f"\n{'─'*44}\n{summary}\n{'─'*44}", "ok"))
        self.after(0, lambda: self._set_status(summary, GREEN))
        self.after(0, lambda: self._sc_freed.set(fmt_size(self._total_freed)))
        self.after(0, lambda: self._sc_tasks.set(str(len(sess.results))))
        self.after(0, lambda: self._sb_freed.config(
            text=fmt_size(self._total_freed) + " freed"))
        self._write_log(sess)
        try:
            self._append_history(summary)
        except Exception:
            pass
        save_config(self._cfg, CONFIG_PATH)

    def _write_log(self, sess: CleanSession):
        path = self._cfg.get("log_path", "")
        if not path:
            return
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(f"\n{'='*60}\n")
                fh.write(f"Run: {datetime.datetime.now()}\n")
                for r in sess.results:
                    status = "OK  " if r.success else "FAIL"
                    err    = f"  err={r.error}" if r.error else ""
                    fh.write(
                        f"  [{r.timestamp}] [{status}] {r.label}"
                        f"  freed={fmt_size(r.freed_bytes)}{err}\n")
                fh.write(f"{sess.summary()}\n")
        except Exception as exc:
            self._log.log(f"Could not write log: {exc}", "warn")

    # ── Quick-action helpers (dashboard tiles) ────────────────────────────────

    def _quick(self, category: str):
        """Run a single system category in a thread."""
        if self._running:
            return
        self._running = True
        self._set_status(f"Running: {category}…", AMBER)

        def _run():
            sess = CleanSession(
                lambda m, l: self.after(0, lambda: self._log.log(m, l)))
            sess.clean_system({category: True})
            self._finish(sess)

        threading.Thread(target=_run, daemon=True).start()

    def _q_recycle(self): self._quick("Recycle Bin")
    def _q_temp(self):    self._quick("Windows Temp")
    def _q_browser(self): self._quick("Browser Cache")
    def _q_wupdate(self): self._quick("Windows Update Cache")
    def _q_ram(self):     self._quick("RAM Optimization")
    def _q_teams(self):   self._quick("Microsoft Teams Cache")
    def _q_dns(self):     self._quick("DNS Cache")
    def _q_crashes(self): self._quick("Crash Dumps")

    def _q_evtlogs(self):
        if not is_admin():
            messagebox.showwarning(
                "Administrator Required",
                "Clearing Event Logs requires Administrator rights.\n\n"
                "Right-click WinCleaner.py → Run as Administrator.")
            return
        self._quick("Event Logs")

    # ── Status bar ────────────────────────────────────────────────────────────

    def _set_status(self, msg: str, color: str = TEXT):
        self.after(0, lambda: self._status_lbl.config(text=msg, fg=color))


# Bind the extracted page builders so the shell stays thin.
WinCleaner._build_all_pages = lambda self: page_mod.build_all_pages(self)
WinCleaner._show_page = lambda self, key: page_mod.show_page(self, key)
WinCleaner._build_dashboard = lambda self, page: page_mod.build_dashboard(self, page)
WinCleaner._build_system = lambda self, page: page_mod.build_system(self, page)
WinCleaner._build_apps = lambda self, page: page_mod.build_apps(self, page)
WinCleaner._build_settings = lambda self, page: page_mod.build_settings(self, page)

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = WinCleaner()
    app.mainloop()