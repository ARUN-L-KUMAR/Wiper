"""
Windows 11 App Data Cleaner
============================
Clears cache, temp, AppData, and leftover files for selected/typed apps.
Run as Administrator for full cleanup capability.
"""

import os
import sys
import shutil
import winreg
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, font
import glob
import time
from pathlib import Path
from datetime import datetime


# ── Paths to scan ───────────────────────────────────────────────────────────
APPDATA_DIRS = [
    os.environ.get("LOCALAPPDATA", ""),
    os.environ.get("APPDATA", ""),
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp"),
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Packages"),
    os.path.join(os.environ.get("PROGRAMDATA", ""), ""),
    "C:\\Windows\\Temp",
]

REGISTRY_HIVES = [
    (winreg.HKEY_CURRENT_USER,  r"Software"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"),
]


# ── Colours / Style ──────────────────────────────────────────────────────────
BG        = "#0d0f14"
SURFACE   = "#13161e"
CARD      = "#1a1e2a"
BORDER    = "#252a38"
ACCENT    = "#4f8ef7"
ACCENT2   = "#7c5cfc"
SUCCESS   = "#22c97a"
DANGER    = "#f75a5a"
WARNING   = "#f7a34f"
TEXT      = "#e8eaf0"
MUTED     = "#6b7280"
HIGHLIGHT = "#1e2840"


# ── Known installed apps (display name → search keyword) ────────────────────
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
                    sub = winreg.OpenKey(key, winreg.EnumKey(key, i))
                    name = winreg.QueryValueEx(sub, "DisplayName")[0]
                    if name and len(name) > 1:
                        apps[name] = name.lower().split()[0]
                except Exception:
                    pass
        except Exception:
            pass
    return dict(sorted(apps.items(), key=lambda x: x[0].lower()))


# ── Core cleaning logic ──────────────────────────────────────────────────────
def find_app_paths(keyword: str):
    keyword_lower = keyword.lower()
    found = []
    for base in APPDATA_DIRS:
        if not base or not os.path.isdir(base):
            continue
        try:
            for entry in os.scandir(base):
                if keyword_lower in entry.name.lower():
                    found.append(entry.path)
        except PermissionError:
            pass
    return found


def delete_path(path: str, log_cb):
    try:
        if os.path.isfile(path) or os.path.islink(path):
            os.remove(path)
            log_cb(f"  🗑  Deleted file: {path}", "success")
        elif os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
            log_cb(f"  📁 Deleted folder: {path}", "success")
    except Exception as e:
        log_cb(f"  ⚠  Could not delete {path}: {e}", "warning")


def clear_registry_keys(keyword: str, log_cb):
    keyword_lower = keyword.lower()
    removed = 0
    for hive, base_path in REGISTRY_HIVES:
        try:
            base_key = winreg.OpenKey(hive, base_path, 0, winreg.KEY_READ)
            count = winreg.QueryInfoKey(base_key)[0]
            to_delete = []
            for i in range(count):
                try:
                    sub_name = winreg.EnumKey(base_key, i)
                    if keyword_lower in sub_name.lower():
                        to_delete.append(sub_name)
                except Exception:
                    pass
            for sub_name in to_delete:
                try:
                    full = f"{base_path}\\{sub_name}"
                    winreg.DeleteKey(winreg.OpenKey(hive, base_path, 0, winreg.KEY_WRITE), sub_name)
                    log_cb(f"  🔑 Removed registry key: {full}", "success")
                    removed += 1
                except Exception as e:
                    log_cb(f"  ⚠  Registry skip {sub_name}: {e}", "warning")
        except Exception:
            pass
    if removed == 0:
        log_cb(f"  ℹ  No registry keys found for '{keyword}'", "info")


def run_cleanup(keywords: list, log_cb, done_cb):
    total_deleted = 0
    for keyword in keywords:
        log_cb(f"\n{'─'*55}", "divider")
        log_cb(f"🔍  Scanning for: {keyword}", "header")
        log_cb(f"{'─'*55}", "divider")

        # 1. File system
        paths = find_app_paths(keyword)
        if paths:
            log_cb(f"  Found {len(paths)} path(s) in AppData / Temp / ProgramData:", "info")
            for p in paths:
                delete_path(p, log_cb)
                total_deleted += 1
        else:
            log_cb("  ℹ  No AppData folders found.", "info")

        # 2. Windows Store / UWP packages
        pkg_root = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Packages")
        if os.path.isdir(pkg_root):
            for pkg in os.scandir(pkg_root):
                if keyword.lower() in pkg.name.lower():
                    delete_path(pkg.path, log_cb)
                    total_deleted += 1

        # 3. Registry
        log_cb("  🔑  Scanning registry…", "info")
        clear_registry_keys(keyword, log_cb)

        # 4. Prefetch (needs admin)
        pf = "C:\\Windows\\Prefetch"
        if os.path.isdir(pf):
            for f in glob.glob(os.path.join(pf, f"*{keyword.upper()}*")):
                delete_path(f, log_cb)
                total_deleted += 1

        log_cb(f"✅  Done with: {keyword}", "success")

    log_cb(f"\n{'═'*55}", "divider")
    log_cb(f"🎉  Cleanup complete! {total_deleted} item(s) removed.", "header")
    done_cb()


# ── GUI ──────────────────────────────────────────────────────────────────────
class AppCleaner(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AppWipe — Windows 11 App Data Cleaner")
        self.geometry("920x700")
        self.minsize(800, 600)
        self.configure(bg=BG)
        self.resizable(True, True)

        # State
        self.installed_apps = {}
        self.check_vars = {}
        self.loading = False

        self._build_ui()
        self._load_apps_async()

    # ── Build UI ──────────────────────────────────────────────────────────
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_header()
        self._build_body()
        self._build_log()
        self._build_footer()

    def _build_header(self):
        hdr = tk.Frame(self, bg=SURFACE, pady=0)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.columnconfigure(1, weight=1)

        # Icon block
        icon_f = tk.Frame(hdr, bg=ACCENT, width=6)
        icon_f.grid(row=0, column=0, sticky="ns", padx=0, pady=0)
        icon_f.grid_propagate(False)

        title_f = tk.Frame(hdr, bg=SURFACE, padx=22, pady=16)
        title_f.grid(row=0, column=1, sticky="w")

        tk.Label(title_f, text="AppWipe", font=("Segoe UI", 22, "bold"),
                 bg=SURFACE, fg=TEXT).pack(anchor="w")
        tk.Label(title_f, text="Windows 11 — Application Data Cleaner",
                 font=("Segoe UI", 10), bg=SURFACE, fg=MUTED).pack(anchor="w")

        # Admin badge
        badge_text = "⚡ Run as Administrator for full access" if not self._is_admin() else "✔ Administrator"
        badge_col  = WARNING if not self._is_admin() else SUCCESS
        tk.Label(hdr, text=badge_text, font=("Segoe UI", 9, "bold"),
                 bg=SURFACE, fg=badge_col, padx=20).grid(row=0, column=2, sticky="e", padx=20)

    def _build_body(self):
        body = tk.Frame(self, bg=BG)
        body.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        body.columnconfigure(0, weight=1, minsize=320)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        self._build_left_panel(body)
        self._build_right_panel(body)

    def _build_left_panel(self, parent):
        lf = tk.Frame(parent, bg=CARD, bd=0)
        lf.grid(row=0, column=0, sticky="nsew", padx=(14, 6), pady=14)
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(2, weight=1)

        # Section title
        sec = tk.Frame(lf, bg=CARD, padx=14, pady=12)
        sec.grid(row=0, column=0, sticky="ew")
        tk.Label(sec, text="📋  Installed Applications",
                 font=("Segoe UI", 11, "bold"), bg=CARD, fg=TEXT).pack(anchor="w")
        tk.Label(sec, text="Tick apps to include in cleanup",
                 font=("Segoe UI", 9), bg=CARD, fg=MUTED).pack(anchor="w")

        # Search bar
        sf = tk.Frame(lf, bg=CARD, padx=14, pady=4)
        sf.grid(row=1, column=0, sticky="ew")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._filter_apps)
        search_entry = tk.Entry(sf, textvariable=self.search_var,
                                bg=BORDER, fg=TEXT, insertbackground=TEXT,
                                relief="flat", font=("Segoe UI", 10),
                                bd=0, highlightthickness=1,
                                highlightcolor=ACCENT, highlightbackground=BORDER)
        search_entry.pack(fill="x", ipady=7)
        search_entry.insert(0, "🔎  Search apps…")
        search_entry.bind("<FocusIn>",  lambda e: search_entry.delete(0, "end") if search_entry.get().startswith("🔎") else None)
        search_entry.bind("<FocusOut>", lambda e: search_entry.insert(0, "🔎  Search apps…") if not search_entry.get() else None)

        # Scrollable checklist
        list_frame = tk.Frame(lf, bg=CARD)
        list_frame.grid(row=2, column=0, sticky="nsew", padx=8, pady=6)
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        canvas = tk.Canvas(list_frame, bg=CARD, bd=0, highlightthickness=0)
        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=canvas.yview)
        self.check_frame = tk.Frame(canvas, bg=CARD)

        self.check_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.check_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

        self.loading_label = tk.Label(self.check_frame, text="⏳  Loading installed apps…",
                                      font=("Segoe UI", 10), bg=CARD, fg=MUTED)
        self.loading_label.pack(pady=20)

        # Select All / None
        btn_row = tk.Frame(lf, bg=CARD, padx=14, pady=8)
        btn_row.grid(row=3, column=0, sticky="ew")
        tk.Button(btn_row, text="Select All", command=self._select_all,
                  bg=BORDER, fg=TEXT, relief="flat", font=("Segoe UI", 9),
                  cursor="hand2", padx=10, pady=4).pack(side="left", padx=(0, 6))
        tk.Button(btn_row, text="Select None", command=self._select_none,
                  bg=BORDER, fg=TEXT, relief="flat", font=("Segoe UI", 9),
                  cursor="hand2", padx=10, pady=4).pack(side="left")

    def _build_right_panel(self, parent):
        rf = tk.Frame(parent, bg=CARD)
        rf.grid(row=0, column=1, sticky="nsew", padx=(6, 14), pady=14)
        rf.columnconfigure(0, weight=1)
        rf.rowconfigure(2, weight=1)

        # Manual entry
        sec2 = tk.Frame(rf, bg=CARD, padx=14, pady=12)
        sec2.grid(row=0, column=0, sticky="ew")
        tk.Label(sec2, text="✏️  Manual Entry",
                 font=("Segoe UI", 11, "bold"), bg=CARD, fg=TEXT).pack(anchor="w")
        tk.Label(sec2, text="Type app name or keyword (one per line)",
                 font=("Segoe UI", 9), bg=CARD, fg=MUTED).pack(anchor="w")

        manual_frame = tk.Frame(rf, bg=CARD, padx=14, pady=4)
        manual_frame.grid(row=1, column=0, sticky="ew")
        manual_frame.columnconfigure(0, weight=1)

        self.manual_text = tk.Text(manual_frame, height=6, bg=BORDER, fg=TEXT,
                                   insertbackground=TEXT, relief="flat",
                                   font=("Consolas", 10), bd=0,
                                   highlightthickness=1,
                                   highlightcolor=ACCENT, highlightbackground=BORDER)
        self.manual_text.grid(row=0, column=0, sticky="ew", ipady=6, padx=2)
        self.manual_text.insert("1.0", "e.g. antigravity\nCCleaner\nSteam")

        # Add / Clear buttons
        manual_btn_row = tk.Frame(rf, bg=CARD, padx=14, pady=4)
        manual_btn_row.grid(row=2, column=0, sticky="ew")
        tk.Button(manual_btn_row, text="🗑  Clear Text", command=lambda: self.manual_text.delete("1.0", "end"),
                  bg=BORDER, fg=MUTED, relief="flat", font=("Segoe UI", 9),
                  cursor="hand2", padx=10, pady=4).pack(side="left")

        # Summary box
        sum_f = tk.Frame(rf, bg=CARD, padx=14, pady=10)
        sum_f.grid(row=3, column=0, sticky="ew")
        tk.Label(sum_f, text="📊  What Gets Cleaned",
                 font=("Segoe UI", 10, "bold"), bg=CARD, fg=TEXT).pack(anchor="w", pady=(0, 6))
        items = [
            ("AppData\\Local",         ACCENT),
            ("AppData\\Roaming",       ACCENT),
            ("AppData\\LocalLow",      ACCENT),
            ("Temp & ProgramData",     ACCENT2),
            ("UWP / Store Packages",   ACCENT2),
            ("Registry keys (Software)", WARNING),
            ("Prefetch files",         WARNING),
        ]
        for label, col in items:
            row = tk.Frame(sum_f, bg=CARD)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="▸", font=("Segoe UI", 9), bg=CARD, fg=col).pack(side="left")
            tk.Label(row, text=f"  {label}", font=("Segoe UI", 9), bg=CARD, fg=MUTED).pack(side="left")

    def _build_log(self):
        log_outer = tk.Frame(self, bg=BG)
        log_outer.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 0))
        log_outer.columnconfigure(0, weight=1)

        tk.Label(log_outer, text="📄  Activity Log",
                 font=("Segoe UI", 10, "bold"), bg=BG, fg=TEXT).grid(row=0, column=0, sticky="w")

        log_frame = tk.Frame(log_outer, bg=SURFACE, bd=0,
                             highlightthickness=1, highlightbackground=BORDER)
        log_frame.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, height=10, bg="#0a0c10", fg=TEXT,
                                font=("Consolas", 9), relief="flat", bd=0,
                                insertbackground=TEXT, state="disabled",
                                wrap="word", padx=10, pady=8,
                                highlightthickness=0)
        log_scroll = tk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.grid(row=0, column=0, sticky="ew")
        log_scroll.grid(row=0, column=1, sticky="ns")

        # Tag colours
        self.log_text.tag_config("success", foreground=SUCCESS)
        self.log_text.tag_config("warning", foreground=WARNING)
        self.log_text.tag_config("danger",  foreground=DANGER)
        self.log_text.tag_config("header",  foreground=ACCENT, font=("Consolas", 9, "bold"))
        self.log_text.tag_config("info",    foreground=MUTED)
        self.log_text.tag_config("divider", foreground=BORDER)

        self._log("AppWipe ready. Select apps and click Clean to begin.", "info")

    def _build_footer(self):
        foot = tk.Frame(self, bg=SURFACE, pady=10)
        foot.grid(row=3, column=0, sticky="ew")
        foot.columnconfigure(1, weight=1)

        # Progress
        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(foot, variable=self.progress_var,
                                        mode="indeterminate", length=200)
        self.progress.grid(row=0, column=0, padx=(14, 12), sticky="w")

        self.status_label = tk.Label(foot, text="Ready", font=("Segoe UI", 9),
                                     bg=SURFACE, fg=MUTED)
        self.status_label.grid(row=0, column=1, sticky="w")

        # Buttons
        btn_f = tk.Frame(foot, bg=SURFACE)
        btn_f.grid(row=0, column=2, sticky="e", padx=14)

        tk.Button(btn_f, text="Clear Log", command=self._clear_log,
                  bg=BORDER, fg=MUTED, relief="flat",
                  font=("Segoe UI", 9), cursor="hand2",
                  padx=14, pady=6).pack(side="left", padx=(0, 8))

        self.clean_btn = tk.Button(btn_f, text="🧹  Clean Selected Apps",
                                   command=self._start_cleanup,
                                   bg=ACCENT, fg="#fff", relief="flat",
                                   font=("Segoe UI", 10, "bold"),
                                   cursor="hand2", padx=20, pady=7,
                                   activebackground=ACCENT2, activeforeground="#fff")
        self.clean_btn.pack(side="left")

    # ── Helpers ───────────────────────────────────────────────────────────
    def _is_admin(self):
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False

    def _log(self, msg: str, tag: str = ""):
        self.log_text.configure(state="normal")
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{ts}] {msg}\n", tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _load_apps_async(self):
        def _load():
            self.installed_apps = get_installed_apps()
            self.after(0, self._populate_checklist)
        threading.Thread(target=_load, daemon=True).start()

    def _populate_checklist(self, filter_text=""):
        for w in self.check_frame.winfo_children():
            w.destroy()
        self.check_vars.clear()

        fl = filter_text.lower()
        for name, keyword in self.installed_apps.items():
            if fl and fl not in name.lower():
                continue
            var = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(self.check_frame, text=name, variable=var,
                                bg=CARD, fg=TEXT, selectcolor=HIGHLIGHT,
                                activebackground=CARD, activeforeground=TEXT,
                                font=("Segoe UI", 9), anchor="w",
                                relief="flat", cursor="hand2",
                                highlightthickness=0)
            cb.pack(fill="x", padx=8, pady=1)
            self.check_vars[name] = (var, keyword)

        if not self.installed_apps:
            tk.Label(self.check_frame, text="No apps found.",
                     font=("Segoe UI", 9), bg=CARD, fg=MUTED).pack(pady=10)

    def _filter_apps(self, *_):
        q = self.search_var.get()
        if q.startswith("🔎"):
            q = ""
        self._populate_checklist(q)

    def _select_all(self):
        for var, _ in self.check_vars.values():
            var.set(True)

    def _select_none(self):
        for var, _ in self.check_vars.values():
            var.set(False)

    def _get_keywords(self):
        keywords = []
        # From checklist
        for name, (var, keyword) in self.check_vars.items():
            if var.get():
                keywords.append(name.split()[0])  # first word = best search token
        # From manual text
        raw = self.manual_text.get("1.0", "end").strip()
        for line in raw.splitlines():
            line = line.strip()
            if line and not line.startswith("e.g"):
                keywords.append(line)
        return list(dict.fromkeys(keywords))  # deduplicate, preserve order

    def _start_cleanup(self):
        if self.loading:
            return
        keywords = self._get_keywords()
        if not keywords:
            messagebox.showwarning("Nothing selected",
                                   "Please tick at least one app or type a name.")
            return

        confirm = messagebox.askyesno(
            "Confirm Cleanup",
            f"This will permanently remove data for:\n\n" +
            "\n".join(f"  • {k}" for k in keywords) +
            "\n\nThis cannot be undone. Continue?"
        )
        if not confirm:
            return

        self.loading = True
        self.clean_btn.configure(state="disabled", text="⏳  Cleaning…", bg=MUTED)
        self.progress.start(12)
        self.status_label.configure(text="Cleaning in progress…", fg=WARNING)

        def _thread():
            run_cleanup(keywords, self._log, self._cleanup_done)

        threading.Thread(target=_thread, daemon=True).start()

    def _cleanup_done(self):
        self.after(0, self._reset_ui)

    def _reset_ui(self):
        self.loading = False
        self.progress.stop()
        self.progress_var.set(0)
        self.clean_btn.configure(state="normal", text="🧹  Clean Selected Apps", bg=ACCENT)
        self.status_label.configure(text="Cleanup complete ✔", fg=SUCCESS)
        self._select_none()


# ── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = AppCleaner()

    # Style ttk progressbar
    style = ttk.Style(app)
    style.theme_use("default")
    style.configure("TProgressbar", troughcolor=BORDER, background=ACCENT,
                    bordercolor=BORDER, lightcolor=ACCENT, darkcolor=ACCENT2)

    app.mainloop()
