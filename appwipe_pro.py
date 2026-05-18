"""
╔══════════════════════════════════════════════════════════════════╗
║              AppWipe Pro — Windows 11 System Cleaner             ║
║  Full control panel with per-app settings + folder picker        ║
║  Run as Administrator for full access                            ║
╚══════════════════════════════════════════════════════════════════╝

Requirements: Python 3.8+ (stdlib only — tkinter, winreg, ctypes)
Run:  python appwipe_pro.py
"""

import os, sys, shutil, glob, time, threading, winreg, ctypes, subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# ─── Admin check ────────────────────────────────────────────────────────────
def is_admin():
    try: return ctypes.windll.shell32.IsUserAnAdmin()
    except: return False

def relaunch_as_admin():
    ctypes.windll.shell32.ShellExecuteW(None,"runas",sys.executable," ".join(sys.argv),None,1)
    sys.exit()

# ─── Palette ─────────────────────────────────────────────────────────────────
BG       = "#0b0d12"
PANEL    = "#11141c"
CARD     = "#171b26"
CARD2    = "#1c2030"
BORDER   = "#252c3d"
ACCENT   = "#3b82f6"
ACCENT_H = "#2563eb"
CYAN     = "#06b6d4"
GREEN    = "#22c55e"
AMBER    = "#f59e0b"
RED      = "#ef4444"
PURPLE   = "#8b5cf6"
TEXT     = "#e2e8f0"
TEXT2    = "#94a3b8"
MUTED    = "#475569"
SEL_BG   = "#1e2d4a"

# ─── Environment paths ───────────────────────────────────────────────────────
LOCALAPPDATA = os.environ.get("LOCALAPPDATA","")
APPDATA      = os.environ.get("APPDATA","")
TEMP         = os.environ.get("TEMP","")
PROGRAMDATA  = os.environ.get("PROGRAMDATA","")
WIN_TEMP     = r"C:\Windows\Temp"
PREFETCH     = r"C:\Windows\Prefetch"
RECYCLE      = r"C:\$Recycle.Bin"
WIN_UPDATE   = r"C:\Windows\SoftwareDistribution\Download"
INET_CACHE   = os.path.join(LOCALAPPDATA,"Microsoft","Windows","INetCache")
THUMB_CACHE  = os.path.join(LOCALAPPDATA,"Microsoft","Windows","Explorer")

# ─── Browser data paths ──────────────────────────────────────────────────────
BROWSER_PATHS = {
    "Chrome": {
        "Cache":    [os.path.join(LOCALAPPDATA,"Google","Chrome","User Data","Default","Cache")],
        "Cookies":  [os.path.join(LOCALAPPDATA,"Google","Chrome","User Data","Default","Cookies")],
        "History":  [os.path.join(LOCALAPPDATA,"Google","Chrome","User Data","Default","History")],
        "Sessions": [os.path.join(LOCALAPPDATA,"Google","Chrome","User Data","Default","Sessions")],
    },
    "Edge": {
        "Cache":    [os.path.join(LOCALAPPDATA,"Microsoft","Edge","User Data","Default","Cache")],
        "Cookies":  [os.path.join(LOCALAPPDATA,"Microsoft","Edge","User Data","Default","Cookies")],
        "History":  [os.path.join(LOCALAPPDATA,"Microsoft","Edge","User Data","Default","History")],
        "Sessions": [os.path.join(LOCALAPPDATA,"Microsoft","Edge","User Data","Default","Sessions")],
    },
    "Firefox": {
        "Cache":    glob.glob(os.path.join(LOCALAPPDATA,"Mozilla","Firefox","Profiles","*","cache2")),
        "Cookies":  glob.glob(os.path.join(APPDATA,"Mozilla","Firefox","Profiles","*","cookies.sqlite")),
        "History":  glob.glob(os.path.join(APPDATA,"Mozilla","Firefox","Profiles","*","places.sqlite")),
    },
    "Opera": {
        "Cache":    [os.path.join(APPDATA,"Opera Software","Opera Stable","Cache")],
    },
    "Brave": {
        "Cache":    [os.path.join(LOCALAPPDATA,"BraveSoftware","Brave-Browser","User Data","Default","Cache")],
    },
}

# ─── Installed app detection ─────────────────────────────────────────────────
def get_installed_apps():
    apps = {}
    hives = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,  r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, path in hives:
        try:
            key = winreg.OpenKey(hive, path)
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    sub  = winreg.OpenKey(key, winreg.EnumKey(key, i))
                    name = winreg.QueryValueEx(sub,"DisplayName")[0].strip()
                    try:   loc = winreg.QueryValueEx(sub,"InstallLocation")[0]
                    except: loc = ""
                    try:   pub = winreg.QueryValueEx(sub,"Publisher")[0]
                    except: pub = ""
                    try:   ver = winreg.QueryValueEx(sub,"DisplayVersion")[0]
                    except: ver = ""
                    try:   size = winreg.QueryValueEx(sub,"EstimatedSize")[0]
                    except: size = 0
                    if name and len(name) > 1:
                        apps[name] = {"location": loc, "publisher": pub,
                                      "version": ver, "size_kb": size}
                except: pass
        except: pass
    return dict(sorted(apps.items(), key=lambda x: x[0].lower()))

# ─── Core cleaning engine ─────────────────────────────────────────────────────
class CleanStats:
    def __init__(self): self.files=0; self.folders=0; self.bytes=0; self.errors=0

def safe_size(path):
    try:
        if os.path.isfile(path): return os.path.getsize(path)
        total=0
        for dp,dn,fn in os.walk(path):
            for f in fn:
                try: total+=os.path.getsize(os.path.join(dp,f))
                except: pass
        return total
    except: return 0

def safe_delete(path, stats, log_cb):
    sz = safe_size(path)
    try:
        if os.path.isfile(path) or os.path.islink(path):
            os.remove(path); stats.files+=1; stats.bytes+=sz
            log_cb(f"  🗑  {path}", "del")
        elif os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
            stats.folders+=1; stats.bytes+=sz
            log_cb(f"  📁  {path}", "del")
    except Exception as e:
        stats.errors+=1
        log_cb(f"  ⚠  {path}  →  {e}", "warn")

def fmt_bytes(b):
    if b<1024: return f"{b} B"
    elif b<1048576: return f"{b/1024:.1f} KB"
    elif b<1073741824: return f"{b/1048576:.1f} MB"
    else: return f"{b/1073741824:.2f} GB"

# ─── Per-module clean functions ───────────────────────────────────────────────

def clean_app_data(keyword, opts, stats, log_cb):
    """AppData, Temp, ProgramData, Registry, Prefetch for a keyword."""
    kw = keyword.lower()
    scan_dirs = [LOCALAPPDATA, APPDATA,
                 os.path.join(LOCALAPPDATA,"Temp"),
                 os.path.join(LOCALAPPDATA,"Packages"),
                 PROGRAMDATA, WIN_TEMP]
    found=[]
    for base in scan_dirs:
        if not base or not os.path.isdir(base): continue
        try:
            for e in os.scandir(base):
                if kw in e.name.lower(): found.append(e.path)
        except: pass

    if "cache" in opts:
        log_cb("  ↳ Cache & Temp…","section")
        for p in found:
            if any(x in p.lower() for x in ["cache","temp","tmp","log"]):
                safe_delete(p, stats, log_cb)

    if "appdata" in opts:
        log_cb("  ↳ AppData folders…","section")
        for p in found:
            safe_delete(p, stats, log_cb)

    if "registry" in opts:
        log_cb("  ↳ Registry keys…","section")
        _clean_registry(kw, stats, log_cb)

    if "prefetch" in opts:
        log_cb("  ↳ Prefetch…","section")
        if os.path.isdir(PREFETCH):
            for f in os.scandir(PREFETCH):
                if kw in f.name.lower():
                    safe_delete(f.path, stats, log_cb)

def _clean_registry(kw, stats, log_cb):
    hives = [
        (winreg.HKEY_CURRENT_USER,  r"Software"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"),
    ]
    for hive, base_path in hives:
        try:
            bk = winreg.OpenKey(hive, base_path, 0, winreg.KEY_READ)
            names=[winreg.EnumKey(bk,i) for i in range(winreg.QueryInfoKey(bk)[0])]
            for n in names:
                if kw in n.lower():
                    try:
                        winreg.DeleteKey(winreg.OpenKey(hive,base_path,0,winreg.KEY_WRITE),n)
                        stats.files+=1
                        log_cb(f"  🔑  {base_path}\\{n}","del")
                    except Exception as e:
                        log_cb(f"  ⚠  Reg {n}: {e}","warn"); stats.errors+=1
        except: pass

def clean_browser_data(browser, data_types, stats, log_cb):
    if browser not in BROWSER_PATHS: return
    paths_map = BROWSER_PATHS[browser]
    for dtype in data_types:
        if dtype in paths_map:
            log_cb(f"  ↳ {browser} {dtype}…","section")
            for p in paths_map[dtype]:
                if p and os.path.exists(p):
                    safe_delete(p, stats, log_cb)

def clean_system_temp(stats, log_cb):
    log_cb("  ↳ %TEMP%…","section")
    _clean_dir_contents(TEMP, stats, log_cb)
    log_cb("  ↳ Windows\\Temp…","section")
    _clean_dir_contents(WIN_TEMP, stats, log_cb)

def _clean_dir_contents(folder, stats, log_cb):
    if not os.path.isdir(folder): return
    for e in os.scandir(folder):
        safe_delete(e.path, stats, log_cb)

def clean_prefetch(stats, log_cb):
    log_cb("  ↳ Prefetch…","section")
    _clean_dir_contents(PREFETCH, stats, log_cb)

def clean_recycle_bin(stats, log_cb):
    log_cb("  ↳ Recycle Bin…","section")
    try:
        subprocess.run(["PowerShell","-Command","Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
                       capture_output=True)
        stats.files+=1
        log_cb("  🗑  Recycle Bin emptied","del")
    except Exception as e:
        log_cb(f"  ⚠  {e}","warn"); stats.errors+=1

def clean_event_logs(stats, log_cb):
    log_cb("  ↳ Event Logs…","section")
    try:
        subprocess.run(["wevtutil","el"], capture_output=True, text=True)
        result = subprocess.run(["wevtutil","el"], capture_output=True, text=True)
        for log_name in result.stdout.strip().splitlines():
            subprocess.run(["wevtutil","cl", log_name], capture_output=True)
        stats.files+=1
        log_cb("  🗑  Event logs cleared","del")
    except Exception as e:
        log_cb(f"  ⚠  {e}","warn"); stats.errors+=1

def clean_windows_update(stats, log_cb):
    log_cb("  ↳ Windows Update cache…","section")
    try:
        subprocess.run(["net","stop","wuauserv"], capture_output=True)
        time.sleep(1)
        _clean_dir_contents(WIN_UPDATE, stats, log_cb)
        subprocess.run(["net","start","wuauserv"], capture_output=True)
        log_cb("  ✔  Windows Update cache cleared","del")
    except Exception as e:
        log_cb(f"  ⚠  {e}","warn"); stats.errors+=1

def optimize_ram(stats, log_cb):
    log_cb("  ↳ RAM / Standby memory flush…","section")
    try:
        # EmptyWorkingSet via PowerShell
        ps = r"""
$code = @"
using System;using System.Runtime.InteropServices;
public class MemUtil{
  [DllImport("psapi.dll")] public static extern int EmptyWorkingSet(IntPtr h);
}
"@
Add-Type $code
$procs = [System.Diagnostics.Process]::GetProcesses()
foreach($p in $procs){try{[MemUtil]::EmptyWorkingSet($p.Handle)|Out-Null}catch{}}
"""
        subprocess.run(["PowerShell","-NoProfile","-Command",ps], capture_output=True)
        log_cb("  ✔  Working sets trimmed","del")
        stats.files+=1
    except Exception as e:
        log_cb(f"  ⚠  {e}","warn"); stats.errors+=1

def clean_custom_paths(paths, stats, log_cb):
    log_cb("  ↳ Custom folders/files…","section")
    for p in paths:
        if os.path.exists(p):
            safe_delete(p, stats, log_cb)
        else:
            log_cb(f"  ⚠  Not found: {p}","warn")

def uninstall_app(app_name, reinstall_path, stats, log_cb):
    log_cb(f"  ↳ Uninstalling {app_name}…","section")
    try:
        # Try winget first
        r = subprocess.run(["winget","uninstall","--name",app_name,"--silent","--accept-source-agreements"],
                           capture_output=True, text=True)
        if r.returncode==0:
            log_cb(f"  ✔  Uninstalled via winget","del"); stats.files+=1
        else:
            # Fallback: registry uninstall string
            cmd = _get_uninstall_cmd(app_name)
            if cmd:
                subprocess.run(cmd, shell=True, capture_output=True)
                log_cb(f"  ✔  Uninstalled via registry cmd","del"); stats.files+=1
            else:
                log_cb(f"  ⚠  No uninstall path found for {app_name}","warn"); stats.errors+=1
    except Exception as e:
        log_cb(f"  ⚠  {e}","warn"); stats.errors+=1

    if reinstall_path and os.path.exists(reinstall_path):
        log_cb(f"  ↳ Reinstalling from {reinstall_path}…","section")
        try:
            subprocess.Popen([reinstall_path])
            log_cb("  ✔  Installer launched","del")
        except Exception as e:
            log_cb(f"  ⚠  {e}","warn")

def _get_uninstall_cmd(app_name):
    hives=[
        (winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive,path in hives:
        try:
            k=winreg.OpenKey(hive,path)
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    sk=winreg.OpenKey(k,winreg.EnumKey(k,i))
                    n=winreg.QueryValueEx(sk,"DisplayName")[0]
                    if n.lower()==app_name.lower():
                        return winreg.QueryValueEx(sk,"UninstallString")[0]
                except: pass
        except: pass
    return None

# ─── GUI ──────────────────────────────────────────────────────────────────────
class AppWipePro(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AppWipe Pro — System Cleaner")
        self.geometry("1200x820")
        self.minsize(1000,700)
        self.configure(bg=BG)
        self.resizable(True,True)

        # State
        self.installed_apps   = {}
        self.app_check_vars   = {}   # name → BooleanVar
        self.app_opts         = {}   # name → {opt: BooleanVar}
        self.custom_paths     = []   # list of paths from folder picker
        self.reinstall_path   = tk.StringVar()
        self.running          = False

        # Per-feature toggles (system section)
        self.feat_sys_temp    = tk.BooleanVar(value=True)
        self.feat_prefetch    = tk.BooleanVar(value=True)
        self.feat_recycle     = tk.BooleanVar(value=True)
        self.feat_event_logs  = tk.BooleanVar(value=False)
        self.feat_win_update  = tk.BooleanVar(value=False)
        self.feat_ram         = tk.BooleanVar(value=False)

        # Browser toggles
        self.browser_vars     = {}  # browser → {type → BooleanVar}
        for b in BROWSER_PATHS:
            self.browser_vars[b] = {}
            for t in BROWSER_PATHS[b]:
                self.browser_vars[b][t] = tk.BooleanVar(value=False)

        self._setup_styles()
        self._build_ui()
        self._load_apps_async()

        if not is_admin():
            self.after(500, self._warn_admin)

    def _warn_admin(self):
        if messagebox.askyesno("Administrator Required",
            "Some features (Prefetch, Event Logs, Windows Update cache, RAM flush) "
            "require Administrator.\n\nRelaunch as Administrator now?"):
            relaunch_as_admin()

    # ── TTK Styles ────────────────────────────────────────────────────────
    def _setup_styles(self):
        s = ttk.Style(self)
        s.theme_use("default")
        s.configure("TProgressbar", troughcolor=BORDER, background=ACCENT,
                     bordercolor=BORDER, lightcolor=ACCENT, darkcolor=ACCENT_H)
        s.configure("Treeview", background=CARD, fieldbackground=CARD,
                     foreground=TEXT, borderwidth=0, rowheight=26)
        s.configure("Treeview.Heading", background=PANEL, foreground=TEXT2,
                     relief="flat", font=("Segoe UI",9,"bold"))
        s.map("Treeview", background=[("selected",SEL_BG)],
               foreground=[("selected",TEXT)])

    # ── Main layout ───────────────────────────────────────────────────────
    def _build_ui(self):
        self.columnconfigure(0,weight=0)
        self.columnconfigure(1,weight=1)
        self.rowconfigure(0,weight=1)
        self._build_sidebar()
        self._build_main()

    # ── Sidebar ───────────────────────────────────────────────────────────
    def _build_sidebar(self):
        sb = tk.Frame(self, bg=PANEL, width=220)
        sb.grid(row=0,column=0,sticky="ns")
        sb.grid_propagate(False)
        sb.columnconfigure(0,weight=1)

        # Logo
        logo = tk.Frame(sb, bg=ACCENT, height=4)
        logo.grid(row=0,column=0,sticky="ew")
        tk.Label(sb, text="AppWipe", font=("Segoe UI",18,"bold"),
                 bg=PANEL, fg=TEXT, pady=12).grid(row=1,column=0)
        tk.Label(sb, text="Pro Cleaner", font=("Segoe UI",9),
                 bg=PANEL, fg=MUTED).grid(row=2,column=0,pady=(0,18))

        # Nav buttons
        self.nav_frames = {}
        self.active_tab = tk.StringVar(value="apps")
        nav_items = [
            ("apps",    "📦  Apps",           self._show_apps),
            ("browser", "🌐  Browser Data",   self._show_browser),
            ("system",  "⚙️  System Cleaner",  self._show_system),
            ("custom",  "📂  Custom Paths",   self._show_custom),
            ("log",     "📄  Activity Log",   self._show_log),
        ]
        for i,(key,label,cmd) in enumerate(nav_items):
            btn = tk.Button(sb, text=label, command=lambda c=cmd,k=key: self._nav(k,c),
                            bg=PANEL, fg=TEXT2, relief="flat",
                            font=("Segoe UI",10), anchor="w",
                            padx=18, pady=10, cursor="hand2",
                            activebackground=SEL_BG, activeforeground=TEXT)
            btn.grid(row=3+i,column=0,sticky="ew")
            self.nav_frames[key] = btn

        # Spacer
        tk.Frame(sb,bg=PANEL).grid(row=20,column=0,sticky="ns")

        # Admin badge
        adm_col = GREEN if is_admin() else AMBER
        adm_txt = "✔ Administrator" if is_admin() else "⚡ Not Admin"
        tk.Label(sb, text=adm_txt, font=("Segoe UI",8,"bold"),
                 bg=PANEL, fg=adm_col, pady=6).grid(row=21,column=0)

        # Run button
        self.run_btn = tk.Button(sb, text="🧹  Run Cleanup",
                                 command=self._start_cleanup,
                                 bg=ACCENT, fg="#fff", relief="flat",
                                 font=("Segoe UI",11,"bold"), pady=14,
                                 cursor="hand2",
                                 activebackground=ACCENT_H, activeforeground="#fff")
        self.run_btn.grid(row=22,column=0,sticky="ew",padx=12,pady=12)

    def _nav(self, key, cmd):
        self.active_tab.set(key)
        for k,btn in self.nav_frames.items():
            btn.configure(bg=SEL_BG if k==key else PANEL,
                          fg=TEXT if k==key else TEXT2)
        cmd()

    # ── Main content area ─────────────────────────────────────────────────
    def _build_main(self):
        self.main = tk.Frame(self, bg=BG)
        self.main.grid(row=0,column=1,sticky="nsew")
        self.main.columnconfigure(0,weight=1)
        self.main.rowconfigure(1,weight=1)

        # Header bar
        self.hdr_frame = tk.Frame(self.main, bg=PANEL, padx=24, pady=14)
        self.hdr_frame.grid(row=0,column=0,sticky="ew")
        self.hdr_title = tk.Label(self.hdr_frame, text="📦  Installed Applications",
                                   font=("Segoe UI",14,"bold"), bg=PANEL, fg=TEXT)
        self.hdr_title.pack(side="left")
        self.hdr_sub = tk.Label(self.hdr_frame, text="Select apps and configure what to clean",
                                 font=("Segoe UI",9), bg=PANEL, fg=MUTED)
        self.hdr_sub.pack(side="left",padx=14)

        # Progress bar (hidden until run)
        self.prog_frame = tk.Frame(self.main, bg=BG)
        self.prog_frame.grid(row=2,column=0,sticky="ew",padx=0,pady=0)
        self.prog = ttk.Progressbar(self.prog_frame,mode="indeterminate",length=400)
        self.prog_label = tk.Label(self.prog_frame, text="", font=("Segoe UI",9),
                                    bg=BG, fg=AMBER)
        self.prog.pack(side="left",padx=14,pady=6)
        self.prog_label.pack(side="left")

        # Content pages
        self.pages = {}
        self._build_page_apps()
        self._build_page_browser()
        self._build_page_system()
        self._build_page_custom()
        self._build_page_log()

        # Show default
        self._nav("apps", self._show_apps)

    def _show_page(self, key, title, sub):
        for k,f in self.pages.items():
            f.grid_remove()
        self.pages[key].grid(row=1,column=0,sticky="nsew")
        self.hdr_title.configure(text=title)
        self.hdr_sub.configure(text=sub)

    def _show_apps(self):
        self._show_page("apps","📦  Installed Applications","Select apps and configure what to clean per app")
    def _show_browser(self):
        self._show_page("browser","🌐  Browser Data","Clear cache, cookies, history per browser")
    def _show_system(self):
        self._show_page("system","⚙️  System Cleaner","Temp files, Recycle Bin, Event logs, RAM flush")
    def _show_custom(self):
        self._show_page("custom","📂  Custom Paths","Pick specific folders or files to wipe")
    def _show_log(self):
        self._show_page("log","📄  Activity Log","Real-time cleanup log")

    # ── PAGE: Apps ────────────────────────────────────────────────────────
    def _build_page_apps(self):
        f = tk.Frame(self.main, bg=BG)
        f.columnconfigure(0,weight=1)
        f.rowconfigure(1,weight=1)
        self.pages["apps"] = f

        # Toolbar
        tb = tk.Frame(f, bg=PANEL, padx=14, pady=8)
        tb.grid(row=0,column=0,sticky="ew")
        self.app_search_var = tk.StringVar()
        self.app_search_var.trace_add("write", self._filter_apps)
        se = tk.Entry(tb, textvariable=self.app_search_var, bg=CARD2, fg=TEXT,
                      insertbackground=TEXT, relief="flat", font=("Segoe UI",10),
                      bd=0, highlightthickness=1, highlightcolor=ACCENT,
                      highlightbackground=BORDER, width=28)
        se.pack(side="left",ipady=6,padx=(0,10))
        se.insert(0,"Search apps…")
        se.bind("<FocusIn>",  lambda e: se.delete(0,"end") if se.get()=="Search apps…" else None)
        se.bind("<FocusOut>", lambda e: se.insert(0,"Search apps…") if not se.get() else None)

        for txt,cmd in [("Select All",self._apps_select_all),
                        ("Select None",self._apps_select_none),
                        ("Expand All",self._apps_expand_all)]:
            tk.Button(tb,text=txt,command=cmd,bg=CARD2,fg=TEXT2,relief="flat",
                      font=("Segoe UI",9),cursor="hand2",padx=10,pady=5).pack(side="left",padx=3)

        self.app_count_lbl = tk.Label(tb, text="Loading…", font=("Segoe UI",9),
                                       bg=PANEL, fg=MUTED)
        self.app_count_lbl.pack(side="right", padx=8)

        # Scrollable app list
        canvas = tk.Canvas(f, bg=BG, bd=0, highlightthickness=0)
        sb2 = tk.Scrollbar(f, orient="vertical", command=canvas.yview, bg=BORDER)
        self.apps_inner = tk.Frame(canvas, bg=BG)
        self.apps_inner.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=self.apps_inner, anchor="nw")
        canvas.configure(yscrollcommand=sb2.set)
        canvas.grid(row=1,column=0,sticky="nsew")
        sb2.grid(row=1,column=1,sticky="ns")
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)),"units"))
        self.apps_canvas = canvas

        self.app_rows = {}  # name → Frame

    def _load_apps_async(self):
        def _load():
            self.installed_apps = get_installed_apps()
            self.after(0, self._populate_apps)
        threading.Thread(target=_load, daemon=True).start()

    def _populate_apps(self, filter_text=""):
        for w in self.apps_inner.winfo_children(): w.destroy()
        self.app_check_vars.clear()
        self.app_opts.clear()
        self.app_rows.clear()

        fl = filter_text.lower()
        shown = 0
        for name, meta in self.installed_apps.items():
            if fl and fl not in name.lower(): continue
            self._add_app_row(name, meta)
            shown+=1

        self.app_count_lbl.configure(text=f"{shown} apps")
        self.apps_canvas.configure(scrollregion=self.apps_canvas.bbox("all"))

    def _add_app_row(self, name, meta):
        check_var = tk.BooleanVar(value=False)
        self.app_check_vars[name] = check_var
        expanded   = tk.BooleanVar(value=False)

        # Opts per app
        opts = {
            "cache":    tk.BooleanVar(value=True),
            "appdata":  tk.BooleanVar(value=True),
            "registry": tk.BooleanVar(value=True),
            "prefetch": tk.BooleanVar(value=True),
            "uninstall":tk.BooleanVar(value=False),
        }
        self.app_opts[name] = opts

        # Outer frame
        outer = tk.Frame(self.apps_inner, bg=BG)
        outer.pack(fill="x", padx=14, pady=2)
        outer.columnconfigure(1,weight=1)
        self.app_rows[name] = outer

        # Row
        row = tk.Frame(outer, bg=CARD, pady=0)
        row.pack(fill="x")
        row.columnconfigure(2,weight=1)

        # Checkbox
        cb = tk.Checkbutton(row, variable=check_var, bg=CARD,
                            selectcolor=SEL_BG, activebackground=CARD,
                            highlightthickness=0, cursor="hand2",
                            command=lambda n=name: self._on_app_check(n))
        cb.grid(row=0,column=0,padx=(10,4),pady=8)

        # Name
        tk.Label(row, text=name, font=("Segoe UI",10),
                 bg=CARD, fg=TEXT, anchor="w").grid(row=0,column=1,sticky="w",padx=4)

        # Meta
        ver_txt = f"v{meta['version']}" if meta.get('version') else ""
        pub_txt = meta.get('publisher','')[:30]
        tk.Label(row, text=f"{ver_txt}  {pub_txt}",
                 font=("Segoe UI",8), bg=CARD, fg=MUTED, anchor="w"
                 ).grid(row=0,column=2,sticky="w",padx=4)

        sz = meta.get('size_kb',0)
        if sz: tk.Label(row, text=fmt_bytes(sz*1024), font=("Segoe UI",8),
                        bg=CARD, fg=MUTED).grid(row=0,column=3,padx=8)

        # Expand toggle
        expand_btn = tk.Button(row, text="▶ Configure",
                               font=("Segoe UI",8), bg=CARD2, fg=TEXT2,
                               relief="flat", cursor="hand2", padx=8, pady=3)
        expand_btn.grid(row=0,column=4,padx=8)

        # Detail panel (hidden initially)
        detail = tk.Frame(outer, bg=CARD2, padx=18, pady=8)

        def _toggle(e=None, d=detail, ev=expanded, ebtn=expand_btn, n=name):
            if ev.get():
                d.pack_forget(); ev.set(False); ebtn.configure(text="▶ Configure")
            else:
                d.pack(fill="x"); ev.set(True); ebtn.configure(text="▼ Configure")
            self.apps_canvas.configure(scrollregion=self.apps_canvas.bbox("all"))

        expand_btn.configure(command=_toggle)

        # Options inside detail
        opt_defs = [
            ("cache",     "🗄  Cache & Temp files"),
            ("appdata",   "📁  AppData folders"),
            ("registry",  "🔑  Registry keys"),
            ("prefetch",  "⚡  Prefetch"),
            ("uninstall", "🔧  Uninstall app (complete removal)"),
        ]
        for col,(key,label) in enumerate(opt_defs):
            tk.Checkbutton(detail, text=label, variable=opts[key],
                           font=("Segoe UI",9), bg=CARD2, fg=TEXT2,
                           selectcolor=SEL_BG, activebackground=CARD2,
                           highlightthickness=0, cursor="hand2",
                           anchor="w").grid(row=0,column=col,padx=10,sticky="w")

        # Reinstall path
        tk.Label(detail, text="Reinstall from (optional .exe):",
                 font=("Segoe UI",8), bg=CARD2, fg=MUTED).grid(row=1,column=0,columnspan=2,sticky="w",pady=(6,0))
        reinstall_var = tk.StringVar()
        opts["reinstall_path"] = reinstall_var
        ri_entry = tk.Entry(detail, textvariable=reinstall_var, width=40,
                            bg=BORDER, fg=TEXT, insertbackground=TEXT,
                            relief="flat", font=("Segoe UI",8), bd=0,
                            highlightthickness=1, highlightcolor=ACCENT, highlightbackground=BORDER)
        ri_entry.grid(row=2,column=0,columnspan=3,sticky="w",ipady=4,pady=(2,0))
        tk.Button(detail, text="Browse…",
                  command=lambda v=reinstall_var: v.set(
                      filedialog.askopenfilename(title="Select installer",filetypes=[("Executables","*.exe"),("All","*.*")])),
                  bg=CARD, fg=TEXT2, relief="flat", font=("Segoe UI",8),
                  cursor="hand2", padx=8).grid(row=2,column=3,padx=(8,0),pady=(2,0))

    def _on_app_check(self, name):
        pass  # can add highlight logic

    def _filter_apps(self, *_):
        q = self.app_search_var.get()
        if q == "Search apps…": q=""
        self._populate_apps(q)

    def _apps_select_all(self):
        for v in self.app_check_vars.values(): v.set(True)
    def _apps_select_none(self):
        for v in self.app_check_vars.values(): v.set(False)
    def _apps_expand_all(self):
        pass  # optional

    # ── PAGE: Browser ─────────────────────────────────────────────────────
    def _build_page_browser(self):
        f = tk.Frame(self.main, bg=BG)
        f.columnconfigure(0,weight=1)
        self.pages["browser"] = f

        tk.Label(f, text="Select what to clear per browser:",
                 font=("Segoe UI",10), bg=BG, fg=TEXT2,
                 padx=20, pady=10).grid(row=0,column=0,sticky="w")

        grid = tk.Frame(f, bg=BG)
        grid.grid(row=1,column=0,sticky="ew",padx=20)

        dtypes_all = ["Cache","Cookies","History","Sessions"]
        browser_icons = {"Chrome":"🟡","Edge":"🔵","Firefox":"🟠","Opera":"🔴","Brave":"🦁"}

        for col,browser in enumerate(BROWSER_PATHS):
            card = tk.Frame(grid, bg=CARD, padx=18, pady=14)
            card.grid(row=0,column=col,padx=8,pady=8,sticky="n")
            icon = browser_icons.get(browser,"🌐")
            tk.Label(card, text=f"{icon} {browser}", font=("Segoe UI",11,"bold"),
                     bg=CARD, fg=TEXT).pack(anchor="w",pady=(0,8))
            for dtype in dtypes_all:
                var = self.browser_vars[browser].get(dtype, tk.BooleanVar(value=False))
                self.browser_vars[browser][dtype] = var
                exists = any(os.path.exists(p) for p in BROWSER_PATHS[browser].get(dtype,[]))
                col_fg = TEXT if exists else MUTED
                tk.Checkbutton(card, text=dtype, variable=var,
                               font=("Segoe UI",9), bg=CARD, fg=col_fg,
                               selectcolor=SEL_BG, activebackground=CARD,
                               highlightthickness=0, cursor="hand2",
                               state="normal" if exists else "disabled"
                               ).pack(anchor="w",pady=2)
            if not exists:
                tk.Label(card, text="(Not installed)", font=("Segoe UI",8),
                         bg=CARD, fg=MUTED).pack(anchor="w",pady=4)

    # ── PAGE: System ──────────────────────────────────────────────────────
    def _build_page_system(self):
        f = tk.Frame(self.main, bg=BG)
        f.columnconfigure(0,weight=1)
        self.pages["system"] = f

        items = [
            (self.feat_sys_temp,   "🗂  System Temp & %TEMP%",
             "C:\\Windows\\Temp and user TEMP folder",                AMBER),
            (self.feat_prefetch,   "⚡  Prefetch Files",
             "C:\\Windows\\Prefetch — speeds reboot next run",        CYAN),
            (self.feat_recycle,    "🗑  Recycle Bin",
             "Permanently empties the Recycle Bin",                   GREEN),
            (self.feat_event_logs, "📋  Windows Event Logs",
             "Clears all Application, System, Security logs",         PURPLE),
            (self.feat_win_update, "🔄  Windows Update Cache",
             "C:\\Windows\\SoftwareDistribution\\Download",           ACCENT),
            (self.feat_ram,        "🧠  RAM Optimization",
             "Trims working sets of all processes",                    RED),
        ]

        for i,(var,title,desc,col) in enumerate(items):
            card = tk.Frame(f, bg=CARD, padx=20, pady=14)
            card.grid(row=i//2,column=i%2,padx=12,pady=8,sticky="ew")
            card.columnconfigure(1,weight=1)
            f.columnconfigure(i%2,weight=1)

            accent_bar = tk.Frame(card, bg=col, width=4)
            accent_bar.grid(row=0,column=0,rowspan=2,sticky="ns",padx=(0,12))

            tk.Label(card, text=title, font=("Segoe UI",11,"bold"),
                     bg=CARD, fg=TEXT).grid(row=0,column=1,sticky="w")
            tk.Label(card, text=desc, font=("Segoe UI",8),
                     bg=CARD, fg=MUTED).grid(row=1,column=1,sticky="w",pady=(2,0))

            tk.Checkbutton(card, variable=var, bg=CARD, selectcolor=SEL_BG,
                           activebackground=CARD, highlightthickness=0,
                           cursor="hand2").grid(row=0,column=2,rowspan=2)

    # ── PAGE: Custom Paths ────────────────────────────────────────────────
    def _build_page_custom(self):
        f = tk.Frame(self.main, bg=BG)
        f.columnconfigure(0,weight=1)
        f.rowconfigure(1,weight=1)
        self.pages["custom"] = f

        # Toolbar
        tb = tk.Frame(f, bg=PANEL, padx=14, pady=10)
        tb.grid(row=0,column=0,sticky="ew")
        tk.Label(tb, text="Add folders or files to wipe on cleanup:",
                 font=("Segoe UI",10), bg=PANEL, fg=TEXT2).pack(side="left",padx=(0,14))
        tk.Button(tb, text="📂  Add Folder",  command=self._pick_folder,
                  bg=ACCENT, fg="#fff", relief="flat", font=("Segoe UI",9,"bold"),
                  cursor="hand2", padx=12, pady=6).pack(side="left", padx=4)
        tk.Button(tb, text="📄  Add File", command=self._pick_file,
                  bg=CARD2, fg=TEXT, relief="flat", font=("Segoe UI",9),
                  cursor="hand2", padx=12, pady=6).pack(side="left", padx=4)
        tk.Button(tb, text="✖  Remove Selected", command=self._remove_custom_path,
                  bg=CARD2, fg=RED, relief="flat", font=("Segoe UI",9),
                  cursor="hand2", padx=12, pady=6).pack(side="left", padx=4)
        tk.Button(tb, text="Clear All", command=self._clear_custom_paths,
                  bg=CARD2, fg=MUTED, relief="flat", font=("Segoe UI",9),
                  cursor="hand2", padx=10, pady=6).pack(side="right", padx=6)

        # Listbox
        lb_frame = tk.Frame(f, bg=CARD, padx=2, pady=2)
        lb_frame.grid(row=1,column=0,sticky="nsew",padx=14,pady=12)
        lb_frame.columnconfigure(0,weight=1)
        lb_frame.rowconfigure(0,weight=1)

        self.custom_lb = tk.Listbox(lb_frame, bg=CARD, fg=TEXT,
                                     selectbackground=SEL_BG, selectforeground=TEXT,
                                     font=("Consolas",10), relief="flat",
                                     highlightthickness=0, bd=0,
                                     activestyle="none")
        lb_scroll = tk.Scrollbar(lb_frame, command=self.custom_lb.yview)
        self.custom_lb.configure(yscrollcommand=lb_scroll.set)
        self.custom_lb.grid(row=0,column=0,sticky="nsew")
        lb_scroll.grid(row=0,column=1,sticky="ns")

        tk.Label(f, text="⚠  All items listed here will be PERMANENTLY deleted during cleanup.",
                 font=("Segoe UI",9), bg=BG, fg=AMBER, pady=6).grid(row=2,column=0)

    def _pick_folder(self):
        path = filedialog.askdirectory(title="Select folder to wipe")
        if path:
            self.custom_paths.append(path)
            self.custom_lb.insert("end", f"📁  {path}")

    def _pick_file(self):
        path = filedialog.askopenfilename(title="Select file to wipe",
                                          filetypes=[("All files","*.*")])
        if path:
            self.custom_paths.append(path)
            self.custom_lb.insert("end", f"📄  {path}")

    def _remove_custom_path(self):
        sel = self.custom_lb.curselection()
        for i in reversed(sel):
            self.custom_lb.delete(i)
            del self.custom_paths[i]

    def _clear_custom_paths(self):
        self.custom_lb.delete(0,"end")
        self.custom_paths.clear()

    # ── PAGE: Log ─────────────────────────────────────────────────────────
    def _build_page_log(self):
        f = tk.Frame(self.main, bg=BG)
        f.columnconfigure(0,weight=1)
        f.rowconfigure(0,weight=1)
        self.pages["log"] = f

        log_frame = tk.Frame(f, bg="#080a0f", bd=0)
        log_frame.grid(row=0,column=0,sticky="nsew",padx=14,pady=12)
        log_frame.columnconfigure(0,weight=1)
        log_frame.rowconfigure(0,weight=1)

        self.log_text = tk.Text(log_frame, bg="#080a0f", fg=TEXT,
                                 font=("Consolas",9), relief="flat", bd=0,
                                 insertbackground=TEXT, state="disabled",
                                 wrap="word", padx=14, pady=10,
                                 highlightthickness=0)
        log_sc = tk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_sc.set)
        self.log_text.grid(row=0,column=0,sticky="nsew")
        log_sc.grid(row=0,column=1,sticky="ns")

        # Tags
        self.log_text.tag_config("del",     foreground=GREEN)
        self.log_text.tag_config("warn",    foreground=AMBER)
        self.log_text.tag_config("err",     foreground=RED)
        self.log_text.tag_config("section", foreground=CYAN)
        self.log_text.tag_config("header",  foreground=ACCENT, font=("Consolas",9,"bold"))
        self.log_text.tag_config("info",    foreground=MUTED)
        self.log_text.tag_config("done",    foreground=GREEN, font=("Consolas",9,"bold"))

        # Toolbar
        tb = tk.Frame(f, bg=PANEL, padx=14, pady=8)
        tb.grid(row=1,column=0,sticky="ew")
        tk.Button(tb, text="Clear Log", command=self._clear_log,
                  bg=CARD2, fg=MUTED, relief="flat", font=("Segoe UI",9),
                  cursor="hand2", padx=10, pady=4).pack(side="left")
        tk.Button(tb, text="Save Log…", command=self._save_log,
                  bg=CARD2, fg=TEXT2, relief="flat", font=("Segoe UI",9),
                  cursor="hand2", padx=10, pady=4).pack(side="left", padx=8)
        self.stat_label = tk.Label(tb, text="", font=("Segoe UI",9,"bold"),
                                    bg=PANEL, fg=GREEN)
        self.stat_label.pack(side="right",padx=8)

        self._log("AppWipe Pro ready. Configure your options and click Run Cleanup.","info")

    def _log(self, msg, tag="info"):
        def _do():
            self.log_text.configure(state="normal")
            ts = datetime.now().strftime("%H:%M:%S")
            self.log_text.insert("end", f"[{ts}]  {msg}\n", tag)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self.after(0, _do)

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0","end")
        self.log_text.configure(state="disabled")

    def _save_log(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                             filetypes=[("Text","*.txt"),("All","*.*")])
        if path:
            with open(path,"w",encoding="utf-8") as fh:
                fh.write(self.log_text.get("1.0","end"))

    # ── Cleanup orchestrator ──────────────────────────────────────────────
    def _start_cleanup(self):
        if self.running: return

        # Gather what's selected
        app_targets = [(n, self.app_opts[n]) for n,v in self.app_check_vars.items() if v.get()]
        browser_targets = {b:{t:v for t,v in tmap.items() if v.get()}
                           for b,tmap in self.browser_vars.items()}
        has_browser = any(browser_targets.values())
        has_system  = any([self.feat_sys_temp.get(), self.feat_prefetch.get(),
                           self.feat_recycle.get(), self.feat_event_logs.get(),
                           self.feat_win_update.get(), self.feat_ram.get()])
        has_custom  = bool(self.custom_paths)

        if not app_targets and not has_browser and not has_system and not has_custom:
            messagebox.showwarning("Nothing selected",
                "Select at least one app, browser data type, system option, or custom path.")
            return

        summary = []
        if app_targets:
            summary.append(f"  • {len(app_targets)} app(s): " + ", ".join(n for n,_ in app_targets[:4]) +
                           (" …" if len(app_targets)>4 else ""))
        if has_browser: summary.append("  • Browser data")
        if has_system:  summary.append("  • System cleanup options")
        if has_custom:  summary.append(f"  • {len(self.custom_paths)} custom path(s)")

        if not messagebox.askyesno("Confirm Cleanup",
            "Permanently clean the following?\n\n" + "\n".join(summary) + "\n\nThis cannot be undone."):
            return

        self.running = True
        self.run_btn.configure(state="disabled", text="⏳  Running…", bg=MUTED)
        self.prog.start(12)
        self.prog_label.configure(text="Cleanup in progress…")
        self._nav("log", self._show_log)

        def _thread():
            stats = CleanStats()
            try:
                # Apps
                for name, opts in app_targets:
                    self._log(f"\n{'─'*52}","header")
                    self._log(f"📦  App: {name}","header")
                    active = [k for k,v in opts.items() if isinstance(v,tk.BooleanVar) and v.get()]
                    clean_app_data(name, active, stats, self._log)
                    if opts["uninstall"].get():
                        rp = opts.get("reinstall_path","")
                        rp = rp.get() if hasattr(rp,"get") else ""
                        uninstall_app(name, rp, stats, self._log)

                # Browsers
                for browser, tmap in browser_targets.items():
                    selected = [t for t,v in tmap.items() if v.get()]
                    if selected:
                        self._log(f"\n{'─'*52}","header")
                        self._log(f"🌐  Browser: {browser}","header")
                        clean_browser_data(browser, selected, stats, self._log)

                # System
                if self.feat_sys_temp.get():
                    self._log("\n⚙️  System Temp","header"); clean_system_temp(stats,self._log)
                if self.feat_prefetch.get():
                    self._log("\n⚙️  Prefetch","header"); clean_prefetch(stats,self._log)
                if self.feat_recycle.get():
                    self._log("\n⚙️  Recycle Bin","header"); clean_recycle_bin(stats,self._log)
                if self.feat_event_logs.get():
                    self._log("\n⚙️  Event Logs","header"); clean_event_logs(stats,self._log)
                if self.feat_win_update.get():
                    self._log("\n⚙️  Windows Update","header"); clean_windows_update(stats,self._log)
                if self.feat_ram.get():
                    self._log("\n⚙️  RAM Optimization","header"); optimize_ram(stats,self._log)

                # Custom paths
                if self.custom_paths:
                    self._log("\n📂  Custom Paths","header")
                    clean_custom_paths(self.custom_paths, stats, self._log)

                # Summary
                self._log(f"\n{'═'*52}","done")
                self._log(f"✅  Cleanup complete!","done")
                self._log(f"    Files/keys removed : {stats.files}","done")
                self._log(f"    Folders removed    : {stats.folders}","done")
                self._log(f"    Space freed        : {fmt_bytes(stats.bytes)}","done")
                self._log(f"    Errors/skipped     : {stats.errors}","warn" if stats.errors else "done")
                self.after(0, lambda: self.stat_label.configure(
                    text=f"✔ Done — {fmt_bytes(stats.bytes)} freed"))

            except Exception as ex:
                self._log(f"Fatal error: {ex}","err")
            finally:
                self.after(0, self._cleanup_done)

        threading.Thread(target=_thread, daemon=True).start()

    def _cleanup_done(self):
        self.running=False
        self.prog.stop()
        self.prog_label.configure(text="Done")
        self.run_btn.configure(state="normal", text="🧹  Run Cleanup", bg=ACCENT)
        self._apps_select_none()

# ─── Entry ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = AppWipePro()
    app.mainloop()
