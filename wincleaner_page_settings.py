"""Settings page builder for WinCleaner."""

import platform
import tkinter as tk

from cleaner_engine import BACKUP_DIR, CONFIG_PATH
from wincleaner_components import CardFrame, FlatBtn, SectionTitle
from wincleaner_theme import (
    ACCENT, BG, BORDER, CARD, CARD2, DIM, FH, FM, FSM, GREEN, RED, SURF,
    TEXT, is_admin,
)


def build_settings(app, page):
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
        FlatBtn(elevate, "⬆  Restart as Administrator", app._request_admin,
                bg=ACCENT, fg=BG, px=14, py=7).pack(anchor="w", padx=16, pady=(0, 14))

    card = CardFrame(page, bg=CARD)
    card.pack(fill="x", padx=24, pady=8)
    tk.Label(card, text="Log File Path", bg=CARD, fg=TEXT,
             font=FH).pack(anchor="w", padx=16, pady=(12, 4))
    tk.Label(card, text="Set where clean session logs should be written after each run.",
             bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=16, pady=(0, 10))

    lp = tk.Frame(card, bg=CARD)
    lp.pack(fill="x", padx=16, pady=(0, 14))
    app._log_path = tk.StringVar(value=app._cfg.get("log_path", ""))
    tk.Entry(lp, textvariable=app._log_path, bg=SURF, fg=TEXT,
             insertbackground=TEXT, relief="flat", font=FM, width=54,
             highlightthickness=1,
             highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)
    FlatBtn(lp, "📂", app._browse_log,
            bg=ACCENT, fg=BG, px=10, py=5, font=FSM).pack(side="left", padx=6)

    FlatBtn(page, "💾  Save Settings", app._save_settings,
            bg=GREEN, fg=BG).pack(anchor="w", padx=24, pady=10)

    tools = CardFrame(page, bg=CARD)
    tools.pack(fill="x", padx=24, pady=(6, 8))
    tk.Label(tools, text="Tools", bg=CARD, fg=TEXT, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=16, pady=(10, 4))

    app._backup_var = tk.BooleanVar(value=app._cfg.get("backup_enabled", False))
    cb = tk.Checkbutton(tools, text="Enable backup before cleaning", variable=app._backup_var,
                        bg=CARD, fg=TEXT, selectcolor=CARD2, activebackground=CARD,
                        activeforeground=TEXT, font=FSM, anchor="w")
    cb.pack(anchor="w", padx=16, pady=(0, 6))

    bd = tk.Frame(tools, bg=CARD)
    bd.pack(fill="x", padx=16, pady=(0, 8))
    app._backup_dir = tk.StringVar(value=BACKUP_DIR)
    tk.Entry(bd, textvariable=app._backup_dir, bg=SURF, fg=TEXT,
             insertbackground=TEXT, relief="flat", font=FM, width=48,
             highlightthickness=1, highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)
    FlatBtn(bd, "Browse", lambda: app._choose_backup_dir(), bg=ACCENT, fg=BG, px=8, py=5, font=FSM).pack(side="left", padx=6)

    rowt = tk.Frame(tools, bg=CARD)
    rowt.pack(fill="x", padx=16, pady=(0, 12))
    FlatBtn(rowt, "Create Desktop Shortcut", app._create_shortcut, bg=ACCENT, fg=BG, px=10, py=7).pack(side="left", padx=(0, 8))
    FlatBtn(rowt, "Rollback Last Clean", app._restore_last_backup, bg=RED, fg=BG, px=10, py=7).pack(side="left")

    tk.Frame(page, bg=BORDER, height=1).pack(fill="x", padx=24, pady=4)

    info = CardFrame(page, bg=CARD)
    info.pack(fill="x", padx=24, pady=8)
    tk.Label(info, text="System Info", bg=CARD, fg=TEXT,
             font=FH).pack(anchor="w", padx=16, pady=(12, 6))
    rows = [
        ("OS", platform.version()),
        ("Machine", platform.machine()),
        ("Python", platform.python_version()),
        ("Admin rights", "Yes ✓" if is_admin() else "No ✗"),
        ("Config path", CONFIG_PATH),
    ]
    for key, value in rows:
        row = tk.Frame(info, bg=CARD)
        row.pack(fill="x", padx=16, pady=2)
        tk.Label(row, text=f"{key}:", bg=CARD, fg=DIM,
                 font=FSM, width=14, anchor="w").pack(side="left")
        tk.Label(row, text=value, bg=CARD, fg=TEXT,
                 font=FM, anchor="w").pack(side="left")
    tk.Frame(info, bg=CARD, height=10).pack()
