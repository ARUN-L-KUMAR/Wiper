"""Dashboard page builder for WinCleaner."""

import os
import shutil
import tkinter as tk

from cleaner_engine import fmt_size
from wincleaner_components import Badge, CardFrame, FlatBtn, StatCard
from wincleaner_theme import (
    ACCENT, AMBER, BG, BORDER, CARD, CARD2, DIM, FB, FH, FSM, GREEN, PURPLE,
    RED,
)


def build_dashboard(app, page):
    hero = CardFrame(page, bg=CARD)
    hero.pack(fill="x", padx=24, pady=(20, 14))

    hero_left = tk.Frame(hero, bg=CARD)
    hero_left.pack(side="left", fill="both", expand=True, padx=18, pady=18)
    Badge(hero_left, "Overview", fg=ACCENT, bg=CARD2).pack(anchor="w")
    tk.Label(hero_left, text="Modern cleanup console for Windows 11", bg=CARD,
             fg="#eef4ff", font=("Segoe UI", 24, "bold"), justify="left").pack(
                 anchor="w", pady=(10, 4))
    tk.Label(hero_left,
             text="Scan the system, inspect installed apps, and run safe one-click maintenance tasks from a single dashboard.",
             bg=CARD, fg=DIM, font=("Segoe UI", 10), justify="left", wraplength=760).pack(
                 anchor="w", pady=(0, 14))
    action_row = tk.Frame(hero_left, bg=CARD)
    action_row.pack(anchor="w")
    FlatBtn(action_row, "🔍  Scan Now", app._start_scan,
            bg=ACCENT, fg=BG, px=14, py=8).pack(side="left", padx=(0, 10))
    FlatBtn(action_row, "▶  Run Full Clean", app._start_clean,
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
    app._sc_apps = StatCard(metrics, "Apps Detected", "—", ACCENT)
    app._sc_sys = StatCard(metrics, "System Junk", "—", AMBER)
    app._sc_freed = StatCard(metrics, "Freed This Run", "0 B", GREEN)
    app._sc_tasks = StatCard(metrics, "Tasks Run", "0", PURPLE)
    for idx, card in enumerate((app._sc_apps, app._sc_sys, app._sc_freed, app._sc_tasks)):
        card.grid(row=0, column=idx, padx=(0 if idx == 0 else 10, 0), sticky="ew")
        metrics.grid_columnconfigure(idx, weight=1)

    app._history_frame = CardFrame(page, bg=CARD)
    app._history_frame.pack(fill="x", padx=24, pady=(6, 8))
    tk.Label(app._history_frame, text="Recent Cleans", bg=CARD, fg="#eef4ff", font=FB).pack(anchor="w", padx=12, pady=(10, 4))

    try:
        root = os.environ.get("SYSTEMDRIVE", "C:") + "\\"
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
    tk.Label(info_card, text="System Quick Info", bg=CARD, fg="#eef4ff", font=FB).pack(anchor="w", padx=12, pady=(10, 4))
    tk.Label(info_card, text=disk_txt, bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=12, pady=2)
    tk.Label(info_card, text=ram_txt, bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=12, pady=(0, 10))

    tk.Label(page, text="Quick actions", bg=BG, fg="#eef4ff", font=FH).pack(anchor="w", padx=24, pady=(8, 8))
    tk.Label(page,
             text="Tap a tile to run the action directly. The cards below are designed for frequent maintenance tasks.",
             bg=BG, fg=DIM, font=FSM, wraplength=980, justify="left").pack(
                 anchor="w", padx=24, pady=(0, 10))
    grid = tk.Frame(page, bg=BG)
    grid.pack(fill="x", padx=24)

    actions = [
        ("🗑  Empty Recycle Bin", "Recycle Bin", app._q_recycle, ACCENT),
        ("🌡  Clear Temp Files", "Windows Temp", app._q_temp, AMBER),
        ("🌐  Browser Cache", "Clear browser caches", app._q_browser, PURPLE),
        ("💾  Windows Update Cache", "SoftwareDistribution", app._q_wupdate, GREEN),
        ("🧠  RAM Optimise", "Empty standby memory", app._q_ram, ACCENT),
        ("📋  Event Logs", "Requires Administrator", app._q_evtlogs, RED),
        ("🍃  Teams Cache", "Microsoft Teams", app._q_teams, AMBER),
        ("🔍  DNS Flush", "ipconfig /flushdns", app._q_dns, PURPLE),
        ("💥  Crash Dumps", "MiniDump + CrashDumps", app._q_crashes, GREEN),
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
        tk.Label(body, text=title, bg=CARD, fg="#eef4ff",
                 font=FB, anchor="w", justify="left", wraplength=260).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(body, text=sub, bg=CARD, fg=DIM,
                 font=FSM, anchor="w", justify="left", wraplength=260).pack(anchor="w", padx=14, pady=(0, 12))
        for widget in (card,) + tuple(card.winfo_children()):
            widget.bind("<Button-1>", lambda _e, c=cmd: c())
            widget.bind("<Enter>", lambda _e, c=card: c.config(bg=CARD2, highlightbackground=ACCENT))
            widget.bind("<Leave>", lambda _e, c=card: c.config(bg=CARD, highlightbackground=BORDER))
