"""Main WinCleaner application window."""

import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from wincleaner.engine import (
    BACKUP_DIR,
    CONFIG_PATH,
    AppEntry,
    CleanSession,
    enum_installed_apps,
    fmt_size,
    get_system_targets,
    load_config,
    save_config,
    scan_system_sizes,
)
from wincleaner.engine import constants as engine_constants
from wincleaner.ui.admin import is_admin, relaunch_as_admin
from wincleaner.ui.rows import AppRow, SysCatRow
from wincleaner.ui.theme import (
    ACCENT, AMBER, BG, BORDER, CARD, CARD2, DIM, F, FB, FH, FM, FSM, FXSM,
    GREEN, MUTE, PURPLE, RED, SURF, TEXT,
)
from wincleaner.ui.widgets import (
    Badge, CardFrame, FlatBtn, LogPane, ScrollFrame, SectionTitle,
    StatCard,
)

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
        self._sys_targets: dict        = {}
        self._custom_paths: list       = list(self._cfg.get("custom_paths", []))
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
            engine_constants.BACKUP_ENABLED = self._cfg.get("backup_enabled", False)
            engine_constants.BACKUP_DIR = self._cfg.get(
                "backup_dir", engine_constants.BACKUP_DIR)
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

    def _build_all_pages(self):
        self._pages: dict = {}
        for key in ("dashboard", "system", "apps", "settings"):
            self._pages[key] = tk.Frame(self._content, bg=BG)
        self._build_dashboard(self._pages["dashboard"])
        self._build_system(self._pages["system"])
        self._build_apps(self._pages["apps"])
        self._build_settings(self._pages["settings"])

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
        sys_tgts = get_system_targets(self._cfg.get("custom_paths", []))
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

    def _show_page(self, key: str):
        for p in self._pages.values():
            p.pack_forget()
        self._pages[key].pack(fill="both", expand=True)
        self._current_page = key
        for k, parts in self._nav_btns.items():
            inner, accent, body = parts
            active = k == key
            inner.config(bg=CARD if active else SURF,
                         highlightbackground=ACCENT if active else BORDER)
            accent.config(bg=ACCENT if active else SURF)
            body.config(bg=CARD if active else SURF)
            for child in body.winfo_children():
                if isinstance(child, tk.Label):
                    child.config(bg=body["bg"], fg=TEXT if active and child is body.winfo_children()[0] else (TEXT if active else DIM))

    # ── Dashboard page ────────────────────────────────────────────────────────

    def _build_dashboard(self, page):
        hero = CardFrame(page, bg=CARD)
        hero.pack(fill="x", padx=24, pady=(20, 14))

        hero_left = tk.Frame(hero, bg=CARD)
        hero_left.pack(side="left", fill="both", expand=True, padx=18, pady=18)
        Badge(hero_left, "Overview", fg=ACCENT, bg=CARD2).pack(anchor="w")
        tk.Label(hero_left, text="Modern cleanup console for Windows 11", bg=CARD,
                 fg=TEXT, font=("Segoe UI", 24, "bold"), justify="left").pack(
                     anchor="w", pady=(10, 4))
        tk.Label(hero_left,
                 text="Scan the system, inspect installed apps, and run safe one-click maintenance tasks from a single dashboard.",
                 bg=CARD, fg=DIM, font=F, justify="left", wraplength=760).pack(
                     anchor="w", pady=(0, 14))
        action_row = tk.Frame(hero_left, bg=CARD)
        action_row.pack(anchor="w")
        FlatBtn(action_row, "🔍  Scan Now", self._start_scan,
                bg=ACCENT, fg=BG, px=14, py=8).pack(side="left", padx=(0, 10))
        FlatBtn(action_row, "▶  Run Full Clean", self._start_clean,
                bg=GREEN, fg=BG, px=14, py=8).pack(side="left")

        hero_stats = tk.Frame(hero, bg=CARD)
        hero_stats.pack(side="right", fill="y", padx=18, pady=18)
        for text, value, color in [
            ("Apps", "—", ACCENT),
            ("System junk", "—", AMBER),
            ("Freed", "0 B", GREEN),
        ]:
            card = CardFrame(hero_stats, bg=CARD2, border=BORDER)
            card.pack(fill="x", pady=5)
            tk.Label(card, text=text, bg=CARD2, fg=DIM, font=FSM).pack(anchor="w", padx=12, pady=(10, 0))
            tk.Label(card, text=value, bg=CARD2, fg=color,
                     font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=12, pady=(2, 10))

        metrics = tk.Frame(page, bg=BG)
        metrics.pack(fill="x", padx=24, pady=(0, 14))
        self._sc_apps   = StatCard(metrics, "Apps Detected",  "—",   ACCENT)
        self._sc_sys    = StatCard(metrics, "System Junk",    "—",   AMBER)
        self._sc_freed  = StatCard(metrics, "Freed This Run", "0 B", GREEN)
        self._sc_tasks  = StatCard(metrics, "Tasks Run",      "0",   PURPLE)
        for idx, c in enumerate((self._sc_apps, self._sc_sys, self._sc_freed, self._sc_tasks)):
            c.grid(row=0, column=idx, padx=(0 if idx == 0 else 10, 0), sticky="ew")
            metrics.grid_columnconfigure(idx, weight=1)

        # Recent clean history (last 5)
        self._history_frame = CardFrame(page, bg=CARD)
        self._history_frame.pack(fill="x", padx=24, pady=(6, 8))
        tk.Label(self._history_frame, text="Recent Cleans", bg=CARD, fg=TEXT, font=FB).pack(anchor='w', padx=12, pady=(10,4))
        # populated by _load_history()

        # System quick info (disk + RAM)
        try:
            root = os.environ.get('SYSTEMDRIVE', 'C:') + "\\"
            du = shutil.disk_usage(root)
            disk_txt = f"Drive {root} — Used {fmt_size(du.used)} / Total {fmt_size(du.total)}"
        except Exception:
            disk_txt = "Drive info unavailable"
        try:
            import psutil
            vm = psutil.virtual_memory()
            ram_txt = f"RAM — Used {fmt_size(vm.used)} / Total {fmt_size(vm.total)}"
        except Exception:
            ram_txt = "Install psutil for RAM details"

        info_card = CardFrame(page, bg=CARD)
        info_card.pack(fill="x", padx=24, pady=(0, 8))
        tk.Label(info_card, text="System Quick Info", bg=CARD, fg=TEXT, font=FB).pack(anchor='w', padx=12, pady=(10,4))
        tk.Label(info_card, text=disk_txt, bg=CARD, fg=DIM, font=FSM).pack(anchor='w', padx=12, pady=2)
        tk.Label(info_card, text=ram_txt, bg=CARD, fg=DIM, font=FSM).pack(anchor='w', padx=12, pady=(0,10))

        tk.Label(page, text="Quick actions", bg=BG, fg=TEXT,
                 font=FH).pack(anchor="w", padx=24, pady=(8, 8))
        tk.Label(page,
                 text="Tap a tile to run the action directly. The cards below are designed for frequent maintenance tasks.",
                 bg=BG, fg=DIM, font=FSM, wraplength=980, justify="left").pack(
                     anchor="w", padx=24, pady=(0, 10))
        grid = tk.Frame(page, bg=BG)
        grid.pack(fill="x", padx=24)

        actions = [
            ("🗑  Empty Recycle Bin",    "Recycle Bin",             self._q_recycle,  ACCENT),
            ("🌡  Clear Temp Files",     "Windows Temp",            self._q_temp,     AMBER),
            ("🌐  Browser Cache",        "Clear browser caches",     self._q_browser,  PURPLE),
            ("💾  Windows Update Cache", "SoftwareDistribution",    self._q_wupdate,  GREEN),
            ("🧠  RAM Optimise",         "Empty standby memory",    self._q_ram,      ACCENT),
            ("📋  Event Logs",          "Requires Administrator",  self._q_evtlogs,  RED),
            ("🍃  Teams Cache",          "Microsoft Teams",         self._q_teams,    AMBER),
            ("🔍  DNS Flush",            "ipconfig /flushdns",      self._q_dns,      PURPLE),
            ("💥  Crash Dumps",          "MiniDump + CrashDumps",   self._q_crashes,  GREEN),
        ]
        for i, (title, sub, cmd, accent) in enumerate(actions):
            col_i = i % 3
            row_i = i // 3
            card = CardFrame(grid, bg=CARD, border=BORDER, cursor="hand2")
            card.grid(row=row_i, column=col_i, padx=5, pady=5, sticky="ew")
            grid.columnconfigure(col_i, weight=1)
            tk.Frame(card, bg=accent, height=3).pack(fill="x")
            body = tk.Frame(card, bg=CARD)
            body.pack(fill="both", expand=True)
            tk.Label(body, text=title, bg=CARD, fg=TEXT,
                     font=FB, anchor="w", justify="left", wraplength=260).pack(anchor="w", padx=14, pady=(12, 2))
            tk.Label(body, text=sub, bg=CARD, fg=DIM,
                     font=FSM, anchor="w", justify="left", wraplength=260).pack(anchor="w", padx=14, pady=(0, 12))
            for w in (card,) + tuple(card.winfo_children()):
                w.bind("<Button-1>", lambda _e, c=cmd: c())
                w.bind("<Enter>",
                       lambda _e, c=card, a=accent: c.config(
                           bg=CARD2, highlightbackground=ACCENT))
                w.bind("<Leave>",
                       lambda _e, c=card: c.config(
                           bg=CARD, highlightbackground=BORDER))

    # ── System page ───────────────────────────────────────────────────────────

    def _build_system(self, page):
        hdr = SectionTitle(page,
                   "System Cleaner",
                   "Choose the built-in Windows cleanup categories you want to scan and clean.")
        hdr.pack(fill="x", padx=24, pady=(18, 8))

        tools = CardFrame(page, bg=CARD)
        tools.pack(fill="x", padx=24, pady=(0, 10))
        tk.Label(tools, text="Bulk actions", bg=CARD, fg=TEXT,
             font=FB).pack(anchor="w", padx=14, pady=(10, 2))
        tk.Label(tools, text="Use these controls to quickly select or clear every category.",
             bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=14, pady=(0, 10))
        row = tk.Frame(tools, bg=CARD)
        row.pack(anchor="w", padx=14, pady=(0, 12))
        FlatBtn(row, "Select All", self._sys_all,
            bg=CARD2, fg=TEXT, px=10, py=5, font=FSM).pack(side="left", padx=(0, 8))
        FlatBtn(row, "Deselect All", self._sys_none,
            bg=CARD2, fg=TEXT, px=10, py=5, font=FSM).pack(side="left", padx=(0, 8))
        FlatBtn(row, "▶ Run System Clean", self._run_system,
            bg=ACCENT, fg=BG, px=14, py=6).pack(side="left")

        self._sys_scroll = ScrollFrame(page, bg=BG)
        self._sys_scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))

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

    # ── Apps page ─────────────────────────────────────────────────────────────

    def _build_apps(self, page):
        hdr = SectionTitle(page,
                           "Installed Applications",
                           "Search for a program, inspect its cache paths, and choose the clean behavior you want.")
        hdr.pack(fill="x", padx=24, pady=(18, 8))
        FlatBtn(hdr, "▶ Run App Clean", self._run_apps,
                bg=ACCENT, fg=BG, px=14, py=6).pack(side="right")

        search = CardFrame(page, bg=CARD)
        search.pack(fill="x", padx=24, pady=(0, 10))
        search_row = tk.Frame(search, bg=CARD)
        search_row.pack(fill="x", padx=14, pady=12)
        tk.Label(search_row, text="🔍", bg=CARD, fg=DIM, font=F).pack(
            side="left", padx=(0, 8))
        self._search = tk.StringVar()
        self._search.trace_add("write", lambda *_: self._filter_apps())
        tk.Entry(search_row, textvariable=self._search, bg=CARD2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=F,
                 width=28, highlightthickness=1,
                 highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)

        filter_bar = tk.Frame(search, bg=CARD)
        filter_bar.pack(fill="x", padx=14, pady=(0, 12))
        self._flt = tk.StringVar(value="all")
        tk.Label(filter_bar, text="Filter", bg=CARD, fg=DIM, font=FSM).pack(side="left", padx=(0, 8))
        for lbl, val in [("All", "all"),
                         ("Has Cache Paths", "cache"),
                         ("Large apps  >100 MB", "large")]:
            chip = tk.Radiobutton(filter_bar, text=lbl, variable=self._flt, value=val,
                                  bg=CARD, fg=DIM, selectcolor=CARD2,
                                  activebackground=CARD, activeforeground=TEXT,
                                  indicatoron=False, font=FSM,
                                  padx=12, pady=6, bd=0,
                                  command=self._filter_apps,
                                  highlightthickness=1,
                                  highlightbackground=BORDER)
            chip.pack(side="left", padx=(0, 10))

        # Select-all controls for app actions
        hdr_controls = tk.Frame(search, bg=CARD)
        hdr_controls.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(hdr_controls, text="Apply to all:", bg=CARD, fg=DIM, font=FSM).pack(side="left", padx=(0, 8))

        self._all_cache_var = tk.BooleanVar(value=False)
        self._all_data_var = tk.BooleanVar(value=False)
        self._all_uninstall_var = tk.BooleanVar(value=False)
        self._all_reinstall_var = tk.BooleanVar(value=False)

        def _make_cb(parent, text, var, cb_fn):
            cb = tk.Checkbutton(parent, text=text, variable=var,
                                bg=CARD, fg=TEXT, selectcolor=CARD2,
                                activebackground=CARD, activeforeground=TEXT,
                                font=FSM, anchor="w")
            cb.pack(side="left", padx=(6, 8))
            var.trace_add("write", lambda *_: cb_fn(var.get()))
            return cb

        _make_cb(hdr_controls, "Cache", self._all_cache_var, lambda v: self._apply_select_all('do_cache', v))
        _make_cb(hdr_controls, "Full Data", self._all_data_var, lambda v: self._apply_select_all('do_data', v))
        _make_cb(hdr_controls, "Uninstall", self._all_uninstall_var, lambda v: self._apply_select_all('do_uninstall', v))
        _make_cb(hdr_controls, "Reinstall", self._all_reinstall_var, lambda v: self._apply_select_all('do_reinstall', v))

        # Master "All" toggle to toggle every action on/off
        self._all_master_var = tk.BooleanVar(value=False)
        def _master_cb(v):
            # set each individual header var (this will call _apply_select_all)
            self._all_cache_var.set(v)
            self._all_data_var.set(v)
            self._all_uninstall_var.set(v)
            self._all_reinstall_var.set(v)

        _make_cb(hdr_controls, "All", self._all_master_var, _master_cb)

        self._app_scroll = ScrollFrame(page, bg=BG)
        self._app_scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        self._app_loading = tk.Label(
            self._app_scroll.inner,
            text="Scanning installed applications…",
            bg=BG, fg=DIM, font=FH)
        self._app_loading.pack(pady=60)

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

    # ── Settings page ─────────────────────────────────────────────────────────

    def _build_settings(self, page):
        hdr = SectionTitle(page,
                   "Settings",
                   "Update the log destination and review environment details.")
        hdr.pack(fill="x", padx=24, pady=(20, 8))

        if not is_admin():
            elevate = CardFrame(page, bg=CARD)
            elevate.pack(fill="x", padx=24, pady=(0, 10))
            tk.Label(elevate, text="Administrator mode", bg=CARD, fg=TEXT,
                     font=FH).pack(anchor="w", padx=16, pady=(12, 4))
            tk.Label(elevate,
                     text="Some cleaners require elevated rights. This button requests a UAC prompt and relaunches WinCleaner with administrator privileges.",
                     bg=CARD, fg=DIM, font=FSM, wraplength=900, justify="left").pack(
                         anchor="w", padx=16, pady=(0, 12))
            FlatBtn(elevate, "⬆  Restart as Administrator", self._request_admin,
                    bg=ACCENT, fg=BG, px=14, py=7).pack(anchor="w", padx=16, pady=(0, 14))

        card = CardFrame(page, bg=CARD)
        card.pack(fill="x", padx=24, pady=8)
        tk.Label(card, text="Log File Path", bg=CARD, fg=TEXT,
             font=FH).pack(anchor="w", padx=16, pady=(12, 4))
        tk.Label(card, text="Set where clean session logs should be written after each run.",
             bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=16, pady=(0, 10))

        lp = tk.Frame(card, bg=CARD)
        lp.pack(fill="x", padx=16, pady=(0, 14))
        self._log_path = tk.StringVar(value=self._cfg.get("log_path", ""))
        tk.Entry(lp, textvariable=self._log_path, bg=SURF, fg=TEXT,
             insertbackground=TEXT, relief="flat", font=FM, width=54,
             highlightthickness=1,
             highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)
        FlatBtn(lp, "📂", self._browse_log,
            bg=ACCENT, fg=BG, px=10, py=5, font=FSM).pack(
                    side="left", padx=6)

        custom = CardFrame(page, bg=CARD)
        custom.pack(fill="x", padx=24, pady=(0, 8))
        tk.Label(custom, text="Custom Paths", bg=CARD, fg=TEXT,
             font=FH).pack(anchor="w", padx=16, pady=(12, 4))
        tk.Label(custom, text="Add folders you want to delete during a system clean. Use with care.",
             bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=16, pady=(0, 10))

        list_wrap = tk.Frame(custom, bg=CARD)
        list_wrap.pack(fill="x", padx=16)
        self._custom_list = tk.Listbox(
            list_wrap,
            bg=CARD2,
            fg=TEXT,
            selectbackground=ACCENT,
            selectforeground=BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            height=5,
            font=FM,
        )
        sb = ttk.Scrollbar(list_wrap, orient="vertical", command=self._custom_list.yview)
        self._custom_list.configure(yscrollcommand=sb.set)
        self._custom_list.pack(side="left", fill="x", expand=True, ipady=4)
        sb.pack(side="right", fill="y")

        self._custom_entry = tk.StringVar(value="")
        entry_row = tk.Frame(custom, bg=CARD)
        entry_row.pack(fill="x", padx=16, pady=(8, 6))
        tk.Entry(entry_row, textvariable=self._custom_entry, bg=SURF, fg=TEXT,
             insertbackground=TEXT, relief="flat", font=FM, width=48,
             highlightthickness=1,
             highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)
        FlatBtn(entry_row, "Add", self._add_custom_path, bg=ACCENT, fg=BG,
            px=10, py=5, font=FSM).pack(side="left", padx=6)
        FlatBtn(entry_row, "Browse", self._browse_custom_path, bg=CARD2, fg=TEXT,
            px=10, py=5, font=FSM).pack(side="left", padx=6)
        FlatBtn(entry_row, "Paste", self._paste_custom_path, bg=CARD2, fg=TEXT,
            px=10, py=5, font=FSM).pack(side="left")

        action_row = tk.Frame(custom, bg=CARD)
        action_row.pack(fill="x", padx=16, pady=(0, 12))
        FlatBtn(action_row, "Remove Selected", self._remove_custom_path, bg=CARD2, fg=TEXT,
            px=10, py=5, font=FSM).pack(side="left", padx=(0, 8))
        FlatBtn(action_row, "Clear All", self._clear_custom_paths, bg=CARD2, fg=TEXT,
            px=10, py=5, font=FSM).pack(side="left")

        self._refresh_custom_list()

        FlatBtn(page, "💾  Save Settings", self._save_settings,
                bg=GREEN, fg=BG).pack(anchor="w", padx=24, pady=10)

        # Backup & Shortcut tools
        tools = CardFrame(page, bg=CARD)
        tools.pack(fill="x", padx=24, pady=(6, 8))
        tk.Label(tools, text="Tools", bg=CARD, fg=TEXT, font=FB).pack(anchor="w", padx=16, pady=(10, 4))

        # Backup enable
        self._backup_var = tk.BooleanVar(value=self._cfg.get("backup_enabled", False))
        cb = tk.Checkbutton(tools, text="Enable backup before cleaning", variable=self._backup_var,
                    bg=CARD, fg=TEXT, selectcolor=CARD2, activebackground=CARD,
                    activeforeground=TEXT, font=FSM, anchor="w")
        cb.pack(anchor="w", padx=16, pady=(0, 6))

        # Backup directory
        bd = tk.Frame(tools, bg=CARD)
        bd.pack(fill="x", padx=16, pady=(0, 8))
        self._backup_dir = tk.StringVar(value=BACKUP_DIR)
        tk.Entry(bd, textvariable=self._backup_dir, bg=SURF, fg=TEXT,
             insertbackground=TEXT, relief="flat", font=FM, width=48,
             highlightthickness=1, highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)
        FlatBtn(bd, "Browse", lambda: self._choose_backup_dir(), bg=ACCENT, fg=BG, px=8, py=5, font=FSM).pack(side="left", padx=6)

        # Shortcut and rollback buttons
        rowt = tk.Frame(tools, bg=CARD)
        rowt.pack(fill="x", padx=16, pady=(0, 12))
        FlatBtn(rowt, "Create Desktop Shortcut", self._create_shortcut, bg=ACCENT, fg=BG, px=10, py=7).pack(side="left", padx=(0,8))
        FlatBtn(rowt, "Rollback Last Clean", self._restore_last_backup, bg=RED, fg=BG, px=10, py=7).pack(side="left")

        tk.Frame(page, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

        # System info card
        info = CardFrame(page, bg=CARD)
        info.pack(fill="x", padx=24, pady=8)
        tk.Label(info, text="System Info", bg=CARD, fg=TEXT,
                 font=FH).pack(anchor="w", padx=16, pady=(12, 6))
        import platform
        rows = [
            ("OS",          platform.version()),
            ("Machine",     platform.machine()),
            ("Python",      platform.python_version()),
            ("Admin rights", "Yes ✓" if is_admin() else "No ✗"),
            ("Config path", CONFIG_PATH),
        ]
        for k, v in rows:
            r = tk.Frame(info, bg=CARD)
            r.pack(fill="x", padx=16, pady=2)
            tk.Label(r, text=f"{k}:", bg=CARD, fg=DIM,
                     font=FSM, width=14, anchor="w").pack(side="left")
            tk.Label(r, text=v, bg=CARD, fg=TEXT,
                     font=FM, anchor="w").pack(side="left")
        tk.Frame(info, bg=CARD, height=10).pack()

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
        self._cfg["custom_paths"] = list(self._custom_paths)
        if self._custom_paths:
            self._cfg.setdefault("system", {})["Custom Paths"] = True
        # apply to engine globals
        try:
            engine_constants.BACKUP_ENABLED = bool(self._backup_var.get())
            engine_constants.BACKUP_DIR = self._backup_dir.get()
        except Exception:
            pass
        save_config(self._cfg, CONFIG_PATH)
        self._set_status("Settings saved.", GREEN)
        self._log.log("Settings saved.", "ok")

    def _refresh_custom_list(self):
        if not hasattr(self, "_custom_list"):
            return
        self._custom_list.delete(0, "end")
        for p in self._custom_paths:
            self._custom_list.insert("end", p)

    def _normalize_custom_path(self, p: str) -> str:
        if not p:
            return ""
        p = os.path.expandvars(p).strip().strip('"')
        p = os.path.normpath(p)
        return p.replace("/", "\\")

    def _add_custom_path(self):
        p = self._normalize_custom_path(self._custom_entry.get())
        if not p:
            return
        if not os.path.isdir(p):
            messagebox.showwarning("Custom Path",
                                   "Please provide a valid folder path.")
            return
        if p.lower() in [x.lower() for x in self._custom_paths]:
            return
        self._custom_paths.append(p)
        self._custom_entry.set("")
        self._refresh_custom_list()
        self._update_custom_targets()

    def _browse_custom_path(self):
        d = filedialog.askdirectory()
        if d:
            self._custom_entry.set(d)
            self._add_custom_path()

    def _paste_custom_path(self):
        try:
            txt = self.clipboard_get()
            if txt:
                self._custom_entry.set(txt)
                self._add_custom_path()
        except Exception:
            messagebox.showinfo("Custom Path", "Could not read clipboard content.")

    def _remove_custom_path(self):
        if not hasattr(self, "_custom_list"):
            return
        sel = list(self._custom_list.curselection())
        if not sel:
            return
        for idx in sorted(sel, reverse=True):
            try:
                del self._custom_paths[idx]
            except Exception:
                pass
        self._refresh_custom_list()
        self._update_custom_targets()

    def _clear_custom_paths(self):
        if not self._custom_paths:
            return
        if not messagebox.askyesno("Custom Paths", "Clear all custom paths?"):
            return
        self._custom_paths = []
        self._refresh_custom_list()
        self._update_custom_targets()

    def _merge_sys_target_sizes(self, new_targets: dict) -> dict:
        if not self._sys_targets:
            return new_targets
        for cat, tlist in new_targets.items():
            old = self._sys_targets.get(cat, [])
            if not old:
                continue
            old_map = {(t.label, t.path, t.kind): t.size_bytes for t in old}
            for t in tlist:
                key = (t.label, t.path, t.kind)
                if t.size_bytes == 0 and key in old_map:
                    t.size_bytes = old_map[key]
        return new_targets

    def _update_custom_targets(self):
        self._cfg["custom_paths"] = list(self._custom_paths)
        if self._custom_paths:
            self._cfg.setdefault("system", {})["Custom Paths"] = True
        if self._scan_done:
            new_targets = get_system_targets(self._cfg.get("custom_paths", []))
            merged = self._merge_sys_target_sizes(new_targets)
            self._sys_targets = merged
            self._populate_system_rows(merged)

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
        sys_tgts = get_system_targets(self._cfg.get("custom_paths", []))
        self._sys_targets = sys_tgts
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

        if self._cfg.get("system", {}).get("Custom Paths"):
            for p in self._cfg.get("custom_paths", []):
                if p:
                    risky.append((
                        f"Custom Path: {p}",
                        "This path will be deleted as specified and cannot be recovered unless backup is enabled.",
                    ))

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
        frm.pack(side='top', fill='both', expand=True, padx=12, pady=(0,8))
        txt = tk.Text(frm, bg=SURF, fg=TEXT, font=FM, wrap='word')
        sb = ttk.Scrollbar(frm, orient='vertical', command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        for label, reason in items:
            txt.insert('end', f"{label}\n  {reason}\n\n")
        txt.config(state='disabled')

        chk_var = tk.BooleanVar(master=top, value=False)
        chk = tk.Checkbutton(
            top,
            text="I understand these actions are permanent and may delete important data.",
            variable=chk_var,
            bg=BG,
            fg=TEXT,
            activebackground=BG,
            activeforeground=TEXT,
            selectcolor=CARD2,
            wraplength=680,
            anchor='w',
            cursor="hand2",
        )
        chk.pack(side='bottom', anchor='w', padx=12, pady=(4,8))

        res = {'ok': False}

        def _on_proceed():
            if not chk_var.get():
                messagebox.showwarning('Confirm', 'Please acknowledge the warning to proceed.')
                return
            res['ok'] = True
            top.destroy()

        btn_frame = tk.Frame(top, bg=BG)
        btn_frame.pack(side='bottom', fill='x', padx=12, pady=8)
        FlatBtn(btn_frame, "Proceed", _on_proceed, bg=RED, fg=BG).pack(side='right', padx=(0,8))
        FlatBtn(btn_frame, "Cancel", top.destroy, bg=CARD2, fg=TEXT).pack(side='right', padx=(0,8))

        top.resizable(True, True)
        top.update_idletasks()
        req_w = max(720, top.winfo_reqwidth())
        req_h = max(420, top.winfo_reqheight())
        top.geometry(f"{req_w}x{req_h}")
        top.minsize(req_w, req_h)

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
        sess.clean_system(self._cfg["system"], self._cfg.get("custom_paths", []))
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
            sess.clean_system({category: True}, self._cfg.get("custom_paths", []))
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
