"""
SystemPurge - Advanced Windows System & Application Cleaner
A full control panel GUI for cleaning app data, system files, and more.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import json
import os
import sys
import shutil
import subprocess
import threading
import winreg
import glob
import ctypes
import time
import tempfile
from pathlib import Path
from datetime import datetime


# ─── CONFIG ────────────────────────────────────────────────────────────────────
CONFIG_FILE = "purge_config.json"
APP_VERSION = "1.0.0"

# Color scheme – dark industrial
BG_DARK    = "#0d0f14"
BG_PANEL   = "#13161e"
BG_CARD    = "#1a1d28"
BG_HOVER   = "#22263a"
ACCENT     = "#e84545"
ACCENT2    = "#ff6b35"
GREEN      = "#39d353"
YELLOW     = "#f0c040"
TEXT_PRI   = "#e8eaf0"
TEXT_SEC   = "#7a7f9a"
TEXT_DIM   = "#3d4160"
BORDER     = "#252840"


# ─── UTILITY ───────────────────────────────────────────────────────────────────
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def run_as_admin():
    if not is_admin():
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        sys.exit()


def bytes_to_human(n):
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def safe_delete(path, log_fn=None):
    """Delete file or folder, return bytes freed."""
    freed = 0
    try:
        p = Path(path)
        if p.is_file():
            freed = p.stat().st_size
            p.unlink(missing_ok=True)
        elif p.is_dir():
            for f in p.rglob("*"):
                if f.is_file():
                    try:
                        freed += f.stat().st_size
                    except:
                        pass
            shutil.rmtree(p, ignore_errors=True)
    except Exception as e:
        if log_fn:
            log_fn(f"  ⚠ Could not delete {path}: {e}", "warn")
    return freed


def get_folder_size(path):
    total = 0
    try:
        for f in Path(path).rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except:
                    pass
    except:
        pass
    return total


# ─── APP DETECTOR ──────────────────────────────────────────────────────────────
class AppDetector:
    REGISTRY_PATHS = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    ]

    @staticmethod
    def get_installed_apps():
        apps = {}
        for hive in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
            for reg_path in AppDetector.REGISTRY_PATHS:
                try:
                    key = winreg.OpenKey(hive, reg_path)
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        try:
                            sub_name = winreg.EnumKey(key, i)
                            sub_key  = winreg.OpenKey(key, sub_name)
                            name = AppDetector._reg_val(sub_key, "DisplayName")
                            if not name:
                                continue
                            install_loc = AppDetector._reg_val(sub_key, "InstallLocation") or ""
                            uninstall   = AppDetector._reg_val(sub_key, "UninstallString") or ""
                            publisher   = AppDetector._reg_val(sub_key, "Publisher") or ""
                            version     = AppDetector._reg_val(sub_key, "DisplayVersion") or ""
                            apps[name] = {
                                "name": name,
                                "install_location": install_loc,
                                "uninstall_string": uninstall,
                                "publisher": publisher,
                                "version": version,
                                "cache_paths": AppDetector._guess_cache_paths(name, install_loc),
                            }
                        except:
                            pass
                except:
                    pass
        return dict(sorted(apps.items()))

    @staticmethod
    def _reg_val(key, value_name):
        try:
            val, _ = winreg.QueryValueEx(key, value_name)
            return val.strip() if isinstance(val, str) else None
        except:
            return None

    @staticmethod
    def _guess_cache_paths(name, install_loc):
        paths = []
        appdata   = os.environ.get("APPDATA", "")
        localapp  = os.environ.get("LOCALAPPDATA", "")
        temp      = tempfile.gettempdir()
        # Slug-based guesses
        slug = name.split()[0] if name else ""
        candidates = [
            os.path.join(localapp, slug, "Cache"),
            os.path.join(localapp, slug, "Temp"),
            os.path.join(appdata,  slug, "Cache"),
            os.path.join(localapp, slug, "User Data", "Default", "Cache"),
            os.path.join(install_loc, "Cache") if install_loc else "",
            os.path.join(install_loc, "Temp")  if install_loc else "",
        ]
        for c in candidates:
            if c and os.path.isdir(c):
                paths.append(c)
        return paths


# ─── CLEANER ENGINE ────────────────────────────────────────────────────────────
class CleanerEngine:
    def __init__(self, log_fn):
        self.log = log_fn
        self.total_freed = 0

    # Browser data
    def clean_browser(self, browser, types):
        profiles = {
            "Chrome": os.path.join(os.environ.get("LOCALAPPDATA",""), "Google","Chrome","User Data"),
            "Edge":   os.path.join(os.environ.get("LOCALAPPDATA",""), "Microsoft","Edge","User Data"),
            "Firefox":os.path.join(os.environ.get("APPDATA",""),       "Mozilla","Firefox","Profiles"),
        }
        base = profiles.get(browser,"")
        if not base or not os.path.isdir(base):
            self.log(f"  ℹ {browser} not found.", "info")
            return
        self.log(f"  🌐 Cleaning {browser}...", "info")
        for root, dirs, files in os.walk(base):
            for folder in dirs:
                fname = folder.lower()
                full  = os.path.join(root, folder)
                if "cache" in types and "cache" in fname:
                    freed = safe_delete(full, self.log)
                    self.total_freed += freed
                    self.log(f"    ✓ Cache: {folder} ({bytes_to_human(freed)})", "ok")
                if "history" in types and fname in ["history","visited links"]:
                    freed = safe_delete(full, self.log)
                    self.total_freed += freed
                    self.log(f"    ✓ History: {folder}", "ok")
                if "cookies" in types and fname == "cookies":
                    freed = safe_delete(full, self.log)
                    self.total_freed += freed
                    self.log(f"    ✓ Cookies: {folder}", "ok")

    # Windows temp & prefetch
    def clean_windows_temp(self):
        paths = [
            tempfile.gettempdir(),
            os.path.join(os.environ.get("WINDIR","C:\\Windows"), "Temp"),
            os.path.join(os.environ.get("WINDIR","C:\\Windows"), "Prefetch"),
            os.path.join(os.environ.get("LOCALAPPDATA",""), "Temp"),
        ]
        self.log("  🪟 Cleaning Windows Temp & Prefetch...", "info")
        for p in paths:
            if os.path.isdir(p):
                freed = safe_delete(p, self.log)
                self.total_freed += freed
                self.log(f"    ✓ {p} ({bytes_to_human(freed)})", "ok")

    # Recycle bin
    def clean_recycle_bin(self):
        self.log("  🗑 Emptying Recycle Bin...", "info")
        try:
            ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x0007)
            self.log("    ✓ Recycle Bin emptied.", "ok")
        except Exception as e:
            self.log(f"    ⚠ {e}", "warn")

    # Event logs
    def clean_event_logs(self):
        self.log("  📋 Clearing Event Logs...", "info")
        try:
            result = subprocess.run(
                ["wevtutil", "el"], capture_output=True, text=True
            )
            for log_name in result.stdout.splitlines():
                subprocess.run(
                    ["wevtutil", "cl", log_name],
                    capture_output=True
                )
            self.log("    ✓ Event logs cleared.", "ok")
        except Exception as e:
            self.log(f"    ⚠ {e}", "warn")

    # Windows Update cache
    def clean_windows_update(self):
        self.log("  🔄 Cleaning Windows Update Cache...", "info")
        wu_path = os.path.join(os.environ.get("WINDIR","C:\\Windows"), "SoftwareDistribution", "Download")
        if os.path.isdir(wu_path):
            freed = safe_delete(wu_path, self.log)
            self.total_freed += freed
            self.log(f"    ✓ Windows Update cache ({bytes_to_human(freed)})", "ok")

    # RAM optimization
    def optimize_ram(self):
        self.log("  🧠 Optimizing RAM...", "info")
        try:
            ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
            self.log("    ✓ Working set trimmed.", "ok")
        except:
            pass
        try:
            subprocess.run(["rundll32.exe", "advapi32.dll,ProcessIdleTasks"], capture_output=True)
            self.log("    ✓ Idle tasks flushed.", "ok")
        except Exception as e:
            self.log(f"    ⚠ {e}", "warn")

    # App-specific cache clean
    def clean_app_cache(self, app_info):
        name = app_info["name"]
        self.log(f"  📦 Cleaning cache for: {name}", "info")
        paths = app_info.get("cache_paths", [])
        if not paths:
            self.log(f"    ℹ No cache paths detected.", "info")
            return
        for p in paths:
            freed = safe_delete(p, self.log)
            self.total_freed += freed
            self.log(f"    ✓ {p} ({bytes_to_human(freed)})", "ok")

    # App complete data clean
    def clean_app_complete(self, app_info):
        name     = app_info["name"]
        install  = app_info.get("install_location","")
        slug     = name.split()[0]
        appdata  = os.environ.get("APPDATA","")
        localapp = os.environ.get("LOCALAPPDATA","")
        self.log(f"  🧹 Full data clean for: {name}", "info")
        all_paths = app_info.get("cache_paths", []) + [
            os.path.join(appdata,  slug),
            os.path.join(localapp, slug),
        ]
        for p in all_paths:
            if p and os.path.isdir(p):
                freed = safe_delete(p, self.log)
                self.total_freed += freed
                self.log(f"    ✓ Removed {p} ({bytes_to_human(freed)})", "ok")

    # Uninstall app
    def uninstall_app(self, app_info):
        name     = app_info["name"]
        uninst   = app_info.get("uninstall_string","")
        self.log(f"  ❌ Uninstalling: {name}", "info")
        if not uninst:
            self.log(f"    ⚠ No uninstall string found.", "warn")
            return
        try:
            subprocess.Popen(uninst, shell=True)
            self.log(f"    ✓ Uninstaller launched for {name}.", "ok")
        except Exception as e:
            self.log(f"    ⚠ {e}", "warn")

    # Custom folder clean
    def clean_custom_path(self, path):
        self.log(f"  📁 Cleaning custom path: {path}", "info")
        freed = safe_delete(path, self.log)
        self.total_freed += freed
        self.log(f"    ✓ Freed {bytes_to_human(freed)}", "ok")


# ─── MAIN GUI ──────────────────────────────────────────────────────────────────
class SystemPurgeApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SystemPurge — Advanced Cleaner")
        self.geometry("1280x820")
        self.minsize(1050, 700)
        self.configure(bg=BG_DARK)
        self.resizable(True, True)

        # State
        self.apps            = {}
        self.app_vars        = {}       # name -> BooleanVar (selected)
        self.app_ops         = {}       # name -> dict of op BooleanVar
        self.browser_vars    = {}
        self.system_vars     = {}
        self.custom_paths    = []
        self.config_data     = {}
        self.running         = False
        self.engine          = None

        self._setup_styles()
        self._build_ui()
        self._load_config()
        self.after(200, self._detect_apps_async)

    # ── STYLES ────────────────────────────────────────────────────────────────
    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Dark.TFrame",        background=BG_DARK)
        style.configure("Panel.TFrame",       background=BG_PANEL)
        style.configure("Card.TFrame",        background=BG_CARD)
        style.configure("Dark.TLabel",        background=BG_DARK,  foreground=TEXT_PRI, font=("Consolas",10))
        style.configure("Panel.TLabel",       background=BG_PANEL, foreground=TEXT_PRI, font=("Consolas",10))
        style.configure("Card.TLabel",        background=BG_CARD,  foreground=TEXT_PRI, font=("Consolas",10))
        style.configure("Accent.TLabel",      background=BG_DARK,  foreground=ACCENT,   font=("Consolas",11,"bold"))
        style.configure("Title.TLabel",       background=BG_DARK,  foreground=TEXT_PRI, font=("Consolas",22,"bold"))
        style.configure("Sub.TLabel",         background=BG_DARK,  foreground=TEXT_SEC, font=("Consolas",9))
        style.configure("Dim.TLabel",         background=BG_CARD,  foreground=TEXT_DIM, font=("Consolas",8))
        style.configure("Dark.TCheckbutton",  background=BG_CARD,  foreground=TEXT_PRI,
                        font=("Consolas",9), selectcolor=BG_CARD, activebackground=BG_CARD,
                        activeforeground=ACCENT)
        style.configure("Dark.TScrollbar",    background=BG_PANEL, troughcolor=BG_DARK,
                        arrowcolor=TEXT_SEC, bordercolor=BG_DARK)
        style.map("Dark.TScrollbar", background=[("active", BG_HOVER)])
        style.configure("Notebook.TNotebook", background=BG_DARK,  borderwidth=0)
        style.configure("Notebook.TNotebook.Tab", background=BG_PANEL, foreground=TEXT_SEC,
                        font=("Consolas",10), padding=[16,6])
        style.map("Notebook.TNotebook.Tab",
                  background=[("selected", BG_CARD)],
                  foreground=[("selected", TEXT_PRI)])

    # ── BUILD UI ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=BG_DARK, pady=0)
        hdr.pack(fill="x", padx=0, pady=0)

        title_row = tk.Frame(hdr, bg=BG_DARK)
        title_row.pack(fill="x", padx=28, pady=(18,2))

        tk.Label(title_row, text="⚡ SYSTEM", font=("Consolas",26,"bold"),
                 bg=BG_DARK, fg=ACCENT).pack(side="left")
        tk.Label(title_row, text="PURGE", font=("Consolas",26,"bold"),
                 bg=BG_DARK, fg=TEXT_PRI).pack(side="left", padx=(6,0))
        tk.Label(title_row, text=f"v{APP_VERSION}",
                 font=("Consolas",10), bg=BG_DARK, fg=TEXT_DIM).pack(side="left", padx=(10,0), pady=(10,0))

        tk.Label(hdr, text="Advanced Windows application & system cleaner — full control panel",
                 font=("Consolas",9), bg=BG_DARK, fg=TEXT_SEC).pack(anchor="w", padx=30)

        # Divider
        tk.Frame(self, bg=ACCENT, height=2).pack(fill="x", padx=0, pady=(10,0))

        # Main body
        body = tk.Frame(self, bg=BG_DARK)
        body.pack(fill="both", expand=True, padx=0, pady=0)

        # Left sidebar (controls)
        self.sidebar = tk.Frame(body, bg=BG_PANEL, width=320)
        self.sidebar.pack(side="left", fill="y", padx=0, pady=0)
        self.sidebar.pack_propagate(False)
        self._build_sidebar()

        # Right content area
        right = tk.Frame(body, bg=BG_DARK)
        right.pack(side="left", fill="both", expand=True)

        # Notebook tabs
        self.notebook = ttk.Notebook(right, style="Notebook.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=0, pady=0)

        self.tab_apps   = tk.Frame(self.notebook, bg=BG_DARK)
        self.tab_sys    = tk.Frame(self.notebook, bg=BG_DARK)
        self.tab_custom = tk.Frame(self.notebook, bg=BG_DARK)
        self.tab_log    = tk.Frame(self.notebook, bg=BG_DARK)

        self.notebook.add(self.tab_apps,   text="  📦 Installed Apps  ")
        self.notebook.add(self.tab_sys,    text="  🖥  System Targets  ")
        self.notebook.add(self.tab_custom, text="  📁 Custom Paths  ")
        self.notebook.add(self.tab_log,    text="  📋 Activity Log  ")

        self._build_apps_tab()
        self._build_system_tab()
        self._build_custom_tab()
        self._build_log_tab()

        # Status bar
        self._build_statusbar()

    # ── SIDEBAR ───────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        pad = dict(padx=16, pady=6)

        tk.Label(self.sidebar, text="ACTIONS", font=("Consolas",9,"bold"),
                 bg=BG_PANEL, fg=TEXT_DIM).pack(anchor="w", padx=16, pady=(18,4))

        self._btn(self.sidebar, "▶  RUN PURGE", ACCENT, self._run_purge).pack(fill="x", **pad)
        self._btn(self.sidebar, "⏹  STOP", "#444466", self._stop_purge).pack(fill="x", **pad)

        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=12, pady=8)

        tk.Label(self.sidebar, text="CONFIG", font=("Consolas",9,"bold"),
                 bg=BG_PANEL, fg=TEXT_DIM).pack(anchor="w", padx=16, pady=(4,4))

        self._btn(self.sidebar, "💾  Save Config", "#1e3a2f", self._save_config).pack(fill="x", **pad)
        self._btn(self.sidebar, "📂  Load Config", "#1e2a3a", self._load_config_dialog).pack(fill="x", **pad)

        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=12, pady=8)

        tk.Label(self.sidebar, text="QUICK SELECT", font=("Consolas",9,"bold"),
                 bg=BG_PANEL, fg=TEXT_DIM).pack(anchor="w", padx=16, pady=(4,4))

        self._btn(self.sidebar, "✅  Select All Apps",   "#1a1d28", self._select_all_apps).pack(fill="x", **pad)
        self._btn(self.sidebar, "❌  Deselect All",      "#1a1d28", self._deselect_all_apps).pack(fill="x", **pad)
        self._btn(self.sidebar, "🔄  Refresh App List",  "#1a1d28", self._detect_apps_async).pack(fill="x", **pad)

        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=12, pady=8)

        # Stats panel
        tk.Label(self.sidebar, text="SESSION STATS", font=("Consolas",9,"bold"),
                 bg=BG_PANEL, fg=TEXT_DIM).pack(anchor="w", padx=16, pady=(4,4))

        stats_frame = tk.Frame(self.sidebar, bg=BG_CARD, padx=12, pady=10)
        stats_frame.pack(fill="x", padx=12, pady=4)

        self.lbl_freed  = self._stat_label(stats_frame, "Space Freed", "0 B")
        self.lbl_ops    = self._stat_label(stats_frame, "Operations",  "0")
        self.lbl_status = self._stat_label(stats_frame, "Status",      "Idle", GREEN)

        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=12, pady=8)

        # Admin warning
        admin_color = GREEN if is_admin() else YELLOW
        admin_text  = "✓ Running as Admin" if is_admin() else "⚠ Not Admin (limited)"
        tk.Label(self.sidebar, text=admin_text, font=("Consolas",8,"bold"),
                 bg=BG_PANEL, fg=admin_color).pack(anchor="w", padx=16, pady=(4,0))
        if not is_admin():
            self._btn(self.sidebar, "🔑  Relaunch as Admin", ACCENT, run_as_admin).pack(fill="x", padx=16, pady=4)

    def _stat_label(self, parent, key, val, val_color=TEXT_PRI):
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x", pady=2)
        tk.Label(row, text=key+":", font=("Consolas",8), bg=BG_CARD, fg=TEXT_SEC).pack(side="left")
        lbl = tk.Label(row, text=val, font=("Consolas",8,"bold"), bg=BG_CARD, fg=val_color)
        lbl.pack(side="right")
        return lbl

    def _btn(self, parent, text, color, cmd):
        btn = tk.Button(parent, text=text, bg=color, fg=TEXT_PRI,
                        font=("Consolas",9,"bold"), relief="flat",
                        activebackground=ACCENT2, activeforeground="white",
                        cursor="hand2", pady=8, command=cmd, bd=0,
                        highlightthickness=0)
        return btn

    # ── APPS TAB ──────────────────────────────────────────────────────────────
    def _build_apps_tab(self):
        top = tk.Frame(self.tab_apps, bg=BG_DARK)
        top.pack(fill="x", padx=16, pady=10)

        tk.Label(top, text="Installed Applications", font=("Consolas",13,"bold"),
                 bg=BG_DARK, fg=TEXT_PRI).pack(side="left")

        self.lbl_app_count = tk.Label(top, text="Detecting...", font=("Consolas",9),
                                      bg=BG_DARK, fg=TEXT_SEC)
        self.lbl_app_count.pack(side="left", padx=14)

        # Search bar
        search_frame = tk.Frame(self.tab_apps, bg=BG_PANEL, pady=6, padx=10)
        search_frame.pack(fill="x", padx=16, pady=(0,8))
        tk.Label(search_frame, text="🔍", bg=BG_PANEL, fg=TEXT_SEC).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace("w", self._filter_apps)
        tk.Entry(search_frame, textvariable=self.search_var,
                 bg=BG_HOVER, fg=TEXT_PRI, insertbackground=ACCENT,
                 font=("Consolas",10), relief="flat", bd=0).pack(side="left", fill="x", expand=True, padx=6)

        # Column headers
        hdr = tk.Frame(self.tab_apps, bg=BG_CARD, pady=5)
        hdr.pack(fill="x", padx=16)
        tk.Label(hdr, text="  APP NAME", width=34, anchor="w",
                 font=("Consolas",8,"bold"), bg=BG_CARD, fg=TEXT_DIM).pack(side="left")
        for op_label in ["Cache", "Full Data", "Uninstall"]:
            tk.Label(hdr, text=op_label, width=10, anchor="center",
                     font=("Consolas",8,"bold"), bg=BG_CARD, fg=TEXT_DIM).pack(side="left")
        tk.Label(hdr, text="CACHE SIZE", width=12, anchor="e",
                 font=("Consolas",8,"bold"), bg=BG_CARD, fg=TEXT_DIM).pack(side="right", padx=10)

        # Scrollable app list
        container = tk.Frame(self.tab_apps, bg=BG_DARK)
        container.pack(fill="both", expand=True, padx=16, pady=(0,4))

        canvas = tk.Canvas(container, bg=BG_DARK, highlightthickness=0)
        # fallback scrollbar
        vbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.apps_inner = tk.Frame(canvas, bg=BG_DARK)
        self.apps_window = canvas.create_window((0,0), window=self.apps_inner, anchor="nw")

        self.apps_inner.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(
            self.apps_window, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(
            int(-1*(e.delta/120)), "units"))

        self.apps_canvas = canvas

    def _build_app_rows(self):
        for w in self.apps_inner.winfo_children():
            w.destroy()
        self.app_vars = {}
        self.app_ops  = {}

        search = self.search_var.get().lower()
        filtered = {k: v for k, v in self.apps.items()
                    if search in k.lower()} if search else self.apps

        self.lbl_app_count.config(text=f"{len(filtered)} / {len(self.apps)} apps")

        for i, (name, info) in enumerate(filtered.items()):
            bg = BG_CARD if i % 2 == 0 else BG_PANEL
            row = tk.Frame(self.apps_inner, bg=bg, pady=3)
            row.pack(fill="x", pady=0)

            # Checkbox + name
            var = tk.BooleanVar(value=self.config_data.get("selected_apps", {}).get(name, False))
            self.app_vars[name] = var
            chk = tk.Checkbutton(row, variable=var, bg=bg, activebackground=bg,
                                 selectcolor=ACCENT, fg=TEXT_PRI, cursor="hand2")
            chk.pack(side="left", padx=(6,0))

            lbl = tk.Label(row, text=name[:38], width=32, anchor="w",
                           font=("Consolas",9), bg=bg, fg=TEXT_PRI)
            lbl.pack(side="left")

            # Op checkboxes
            ops = {}
            defaults = self.config_data.get("app_ops", {}).get(name, {})
            for op in ["cache", "full_data", "uninstall"]:
                v = tk.BooleanVar(value=defaults.get(op, op == "cache"))
                ops[op] = v
                cb = tk.Checkbutton(row, variable=v, bg=bg, activebackground=bg,
                                    selectcolor=ACCENT2, width=8, cursor="hand2")
                cb.pack(side="left", padx=2)
            self.app_ops[name] = ops

            # Cache size label (computed lazily)
            size_lbl = tk.Label(row, text="...", width=12, anchor="e",
                                font=("Consolas",8), bg=bg, fg=TEXT_DIM)
            size_lbl.pack(side="right", padx=10)
            threading.Thread(target=self._compute_size,
                             args=(info, size_lbl), daemon=True).start()

    def _compute_size(self, info, label):
        total = sum(get_folder_size(p) for p in info.get("cache_paths",[]) if os.path.isdir(p))
        text  = bytes_to_human(total) if total else "—"
        self.after(0, lambda: label.config(text=text, fg=YELLOW if total > 50*1024*1024 else TEXT_DIM))

    def _filter_apps(self, *_):
        self._build_app_rows()

    # ── SYSTEM TAB ────────────────────────────────────────────────────────────
    def _build_system_tab(self):
        tk.Label(self.tab_sys, text="System Cleaning Targets",
                 font=("Consolas",13,"bold"), bg=BG_DARK, fg=TEXT_PRI).pack(
                 anchor="w", padx=16, pady=(14,8))

        sections = [
            ("🌐 Browser Data", [
                ("Chrome — Cache",    "chrome_cache"),
                ("Chrome — History",  "chrome_history"),
                ("Chrome — Cookies",  "chrome_cookies"),
                ("Edge — Cache",      "edge_cache"),
                ("Edge — History",    "edge_history"),
                ("Firefox — Cache",   "firefox_cache"),
                ("Firefox — History", "firefox_history"),
            ]),
            ("🪟 Windows System", [
                ("Temp & Prefetch",       "win_temp"),
                ("Recycle Bin",           "recycle_bin"),
                ("Event Logs",            "event_logs"),
                ("Windows Update Cache",  "win_update"),
            ]),
            ("🧠 Performance", [
                ("RAM / Memory Optimize", "ram_optimize"),
            ]),
        ]

        saved = self.config_data.get("system_targets", {})
        scroll_f, inner = self._make_scrollable(self.tab_sys)
        scroll_f.pack(fill="both", expand=True, padx=16, pady=4)

        for section_title, items in sections:
            grp = tk.LabelFrame(inner, text=f"  {section_title}  ",
                                font=("Consolas",10,"bold"),
                                bg=BG_CARD, fg=ACCENT, bd=1,
                                relief="groove", labelanchor="nw")
            grp.pack(fill="x", pady=8, padx=4, ipady=6)

            for display, key in items:
                var = tk.BooleanVar(value=saved.get(key, True))
                self.system_vars[key] = var
                row = tk.Frame(grp, bg=BG_CARD)
                row.pack(fill="x", padx=10, pady=2)
                tk.Checkbutton(row, variable=var, bg=BG_CARD, activebackground=BG_CARD,
                               selectcolor=ACCENT, fg=TEXT_PRI, cursor="hand2").pack(side="left")
                tk.Label(row, text=display, font=("Consolas",9),
                         bg=BG_CARD, fg=TEXT_PRI).pack(side="left", padx=4)

    # ── CUSTOM PATHS TAB ─────────────────────────────────────────────────────
    def _build_custom_tab(self):
        tk.Label(self.tab_custom, text="Custom Folders / Files to Clean",
                 font=("Consolas",13,"bold"), bg=BG_DARK, fg=TEXT_PRI).pack(
                 anchor="w", padx=16, pady=(14,4))
        tk.Label(self.tab_custom,
                 text="Add any folder or file paths. These will be fully deleted during a purge.",
                 font=("Consolas",9), bg=BG_DARK, fg=TEXT_SEC).pack(anchor="w", padx=16, pady=(0,10))

        btn_row = tk.Frame(self.tab_custom, bg=BG_DARK)
        btn_row.pack(fill="x", padx=16, pady=(0,8))
        self._btn(btn_row, "📁  Add Folder", "#1e3a2f", self._add_custom_folder).pack(side="left", padx=(0,8))
        self._btn(btn_row, "📄  Add File",   "#1e2a3a", self._add_custom_file).pack(side="left", padx=(0,8))
        self._btn(btn_row, "🗑  Clear All",  "#3a1e1e", self._clear_custom_paths).pack(side="left")

        # Listbox
        list_frame = tk.Frame(self.tab_custom, bg=BG_CARD, bd=1, relief="flat")
        list_frame.pack(fill="both", expand=True, padx=16, pady=4)

        self.custom_list = tk.Listbox(list_frame, bg=BG_CARD, fg=TEXT_PRI,
                                      font=("Consolas",9), selectbackground=ACCENT,
                                      selectforeground="white", relief="flat",
                                      activestyle="none", bd=0)
        self.custom_list.pack(side="left", fill="both", expand=True, padx=6, pady=6)

        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.custom_list.yview)
        sb.pack(side="right", fill="y")
        self.custom_list.configure(yscrollcommand=sb.set)

        # Load saved custom paths
        for p in self.config_data.get("custom_paths", []):
            self.custom_list.insert("end", p)

        rm_btn = tk.Frame(self.tab_custom, bg=BG_DARK)
        rm_btn.pack(fill="x", padx=16, pady=4)
        self._btn(rm_btn, "➖  Remove Selected", "#3a1e1e", self._remove_custom_selected).pack(side="left")

    def _add_custom_folder(self):
        p = filedialog.askdirectory(title="Select Folder to Clean")
        if p:
            self.custom_list.insert("end", p)

    def _add_custom_file(self):
        p = filedialog.askopenfilename(title="Select File to Clean")
        if p:
            self.custom_list.insert("end", p)

    def _clear_custom_paths(self):
        self.custom_list.delete(0, "end")

    def _remove_custom_selected(self):
        sel = self.custom_list.curselection()
        for i in reversed(sel):
            self.custom_list.delete(i)

    # ── LOG TAB ──────────────────────────────────────────────────────────────
    def _build_log_tab(self):
        top = tk.Frame(self.tab_log, bg=BG_DARK)
        top.pack(fill="x", padx=16, pady=10)
        tk.Label(top, text="Activity Log", font=("Consolas",13,"bold"),
                 bg=BG_DARK, fg=TEXT_PRI).pack(side="left")
        self._btn(top, "🗑  Clear Log", "#3a1e1e", self._clear_log).pack(side="right")
        self._btn(top, "💾  Save Log",  "#1e2a3a", self._save_log).pack(side="right", padx=8)

        self.log_text = scrolledtext.ScrolledText(
            self.tab_log, bg="#080a0f", fg=TEXT_PRI,
            font=("Consolas",9), relief="flat", bd=0,
            insertbackground=ACCENT, wrap="word",
            state="disabled"
        )
        self.log_text.pack(fill="both", expand=True, padx=16, pady=(0,10))

        # Tag colors
        self.log_text.tag_config("info",    foreground=TEXT_SEC)
        self.log_text.tag_config("ok",      foreground=GREEN)
        self.log_text.tag_config("warn",    foreground=YELLOW)
        self.log_text.tag_config("error",   foreground=ACCENT)
        self.log_text.tag_config("section", foreground=ACCENT2)
        self.log_text.tag_config("heading", foreground=TEXT_PRI)

    # ── STATUS BAR ───────────────────────────────────────────────────────────
    def _build_statusbar(self):
        bar = tk.Frame(self, bg=BG_PANEL, pady=5)
        bar.pack(fill="x", side="bottom")
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", side="bottom")

        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(bar, variable=self.progress_var,
                                        maximum=100, length=300, mode="indeterminate")
        self.progress.pack(side="left", padx=16)

        self.lbl_progress_text = tk.Label(bar, text="Ready", font=("Consolas",9),
                                          bg=BG_PANEL, fg=TEXT_SEC)
        self.lbl_progress_text.pack(side="left", padx=8)

        tk.Label(bar, text=f"SystemPurge {APP_VERSION}",
                 font=("Consolas",8), bg=BG_PANEL, fg=TEXT_DIM).pack(side="right", padx=16)

    # ── HELPERS ──────────────────────────────────────────────────────────────
    def _make_scrollable(self, parent):
        frame = tk.Frame(parent, bg=BG_DARK)
        canvas = tk.Canvas(frame, bg=BG_DARK, highlightthickness=0)
        vbar   = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, bg=BG_DARK)
        win   = canvas.create_window((0,0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
        return frame, inner

    def _log(self, msg, tag="info"):
        self.log_text.configure(state="normal")
        ts  = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{ts}] {msg}\n", tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.update_idletasks()

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0","end")
        self.log_text.configure(state="disabled")

    def _save_log(self):
        p = filedialog.asksaveasfilename(defaultextension=".txt",
            filetypes=[("Text","*.txt"),("All","*.*")],
            title="Save Log")
        if p:
            content = self.log_text.get("1.0","end")
            Path(p).write_text(content, encoding="utf-8")
            messagebox.showinfo("Saved", f"Log saved to:\n{p}")

    # ── APP DETECTION ────────────────────────────────────────────────────────
    def _detect_apps_async(self):
        self.lbl_app_count.config(text="Detecting apps…")
        self.lbl_progress_text.config(text="Scanning registry…")
        self.progress.start(10)
        threading.Thread(target=self._detect_apps_thread, daemon=True).start()

    def _detect_apps_thread(self):
        self.apps = AppDetector.get_installed_apps()
        self.after(0, self._on_apps_detected)

    def _on_apps_detected(self):
        self.progress.stop()
        self.lbl_progress_text.config(text="Ready")
        self._build_app_rows()
        self._log(f"Detected {len(self.apps)} installed applications.", "section")

    # ── SELECT HELPERS ───────────────────────────────────────────────────────
    def _select_all_apps(self):
        for v in self.app_vars.values():
            v.set(True)

    def _deselect_all_apps(self):
        for v in self.app_vars.values():
            v.set(False)

    # ── PURGE ────────────────────────────────────────────────────────────────
    def _run_purge(self):
        if self.running:
            return
        self.running = True
        self.lbl_status.config(text="Running", fg=ACCENT)
        self.notebook.select(3)   # Switch to log tab
        self.progress.start(12)
        self.lbl_progress_text.config(text="Purging…")
        threading.Thread(target=self._purge_thread, daemon=True).start()

    def _stop_purge(self):
        self.running = False

    def _purge_thread(self):
        engine = CleanerEngine(self._log)
        self._log("=" * 60, "section")
        self._log("  SYSTEMPURGE STARTED", "section")
        self._log("=" * 60, "section")
        ops_done = 0

        # ── App operations ──
        selected = [(name, info) for name, info in self.apps.items()
                    if self.app_vars.get(name, tk.BooleanVar()).get()]

        if selected:
            self._log(f"\n▶ APPLICATION CLEANING ({len(selected)} selected)", "heading")
            for name, info in selected:
                if not self.running:
                    break
                ops = self.app_ops.get(name, {})
                if ops.get("cache", tk.BooleanVar()).get():
                    engine.clean_app_cache(info)
                    ops_done += 1
                if ops.get("full_data", tk.BooleanVar()).get():
                    engine.clean_app_complete(info)
                    ops_done += 1
                if ops.get("uninstall", tk.BooleanVar()).get():
                    engine.uninstall_app(info)
                    ops_done += 1

        # ── Browser data ──
        sv = self.system_vars
        def sv_get(k):
            v = sv.get(k)
            return v.get() if v else False

        self._log("\n▶ BROWSER DATA", "heading")
        for browser, prefix in [("Chrome","chrome"), ("Edge","edge"), ("Firefox","firefox")]:
            types = []
            if sv_get(f"{prefix}_cache"):   types.append("cache")
            if sv_get(f"{prefix}_history"): types.append("history")
            if sv_get(f"{prefix}_cookies"): types.append("cookies")
            if types:
                engine.clean_browser(browser, types)
                ops_done += 1

        # ── System ──
        self._log("\n▶ SYSTEM TARGETS", "heading")
        if sv_get("win_temp"):      engine.clean_windows_temp();    ops_done += 1
        if sv_get("recycle_bin"):   engine.clean_recycle_bin();     ops_done += 1
        if sv_get("event_logs"):    engine.clean_event_logs();      ops_done += 1
        if sv_get("win_update"):    engine.clean_windows_update();  ops_done += 1
        if sv_get("ram_optimize"):  engine.optimize_ram();          ops_done += 1

        # ── Custom paths ──
        paths = self.custom_list.get(0, "end")
        if paths:
            self._log("\n▶ CUSTOM PATHS", "heading")
            for p in paths:
                if not self.running:
                    break
                engine.clean_custom_path(p)
                ops_done += 1

        self._log("\n" + "=" * 60, "section")
        self._log(f"  PURGE COMPLETE — Freed {bytes_to_human(engine.total_freed)}", "section")
        self._log("=" * 60, "section")

        self.after(0, lambda: self._purge_done(engine.total_freed, ops_done))

    def _purge_done(self, freed, ops):
        self.running = False
        self.progress.stop()
        self.lbl_progress_text.config(text="Done")
        self.lbl_freed.config(text=bytes_to_human(freed), fg=GREEN)
        self.lbl_ops.config(text=str(ops))
        self.lbl_status.config(text="Done", fg=GREEN)
        messagebox.showinfo("Purge Complete",
                            f"✅ Purge finished!\n\nSpace Freed: {bytes_to_human(freed)}\nOperations: {ops}")

    # ── CONFIG ────────────────────────────────────────────────────────────────
    def _build_config_dict(self):
        return {
            "selected_apps": {n: v.get() for n, v in self.app_vars.items()},
            "app_ops":       {n: {op: v.get() for op, v in ops.items()}
                              for n, ops in self.app_ops.items()},
            "system_targets":{k: v.get() for k, v in self.system_vars.items()},
            "custom_paths":  list(self.custom_list.get(0, "end")),
        }

    def _save_config(self):
        p = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON config","*.json"),("All","*.*")],
            initialfile=CONFIG_FILE,
            title="Save Config")
        if p:
            with open(p, "w") as f:
                json.dump(self._build_config_dict(), f, indent=2)
            messagebox.showinfo("Saved", f"Config saved to:\n{p}")

    def _load_config(self):
        if os.path.isfile(CONFIG_FILE):
            try:
                with open(CONFIG_FILE) as f:
                    self.config_data = json.load(f)
            except:
                self.config_data = {}

    def _load_config_dialog(self):
        p = filedialog.askopenfilename(
            filetypes=[("JSON config","*.json"),("All","*.*")],
            title="Load Config")
        if p:
            try:
                with open(p) as f:
                    self.config_data = json.load(f)
                self._detect_apps_async()
                messagebox.showinfo("Loaded", f"Config loaded:\n{p}")
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def on_close(self):
        # Auto-save config on exit
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(self._build_config_dict(), f, indent=2)
        except:
            pass
        self.destroy()


# ─── ENTRY POINT ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = SystemPurgeApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()