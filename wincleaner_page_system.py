"""System page builder for WinCleaner."""

import tkinter as tk

from wincleaner_components import CardFrame, FlatBtn, ScrollFrame, SectionTitle
from wincleaner_theme import ACCENT, BG, CARD, CARD2, DIM, FSM, TEXT


def build_system(app, page):
    hdr = SectionTitle(page,
                       "System Cleaner",
                       "Choose the built-in Windows cleanup categories you want to scan and clean.")
    hdr.pack(fill="x", padx=24, pady=(18, 8))

    tools = CardFrame(page, bg=CARD)
    tools.pack(fill="x", padx=24, pady=(0, 10))
    tk.Label(tools, text="Bulk actions", bg=CARD, fg=TEXT, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
    tk.Label(tools, text="Use these controls to quickly select or clear every category.",
             bg=CARD, fg=DIM, font=FSM).pack(anchor="w", padx=14, pady=(0, 10))
    row = tk.Frame(tools, bg=CARD)
    row.pack(anchor="w", padx=14, pady=(0, 12))
    FlatBtn(row, "Select All", app._sys_all,
            bg=CARD2, fg=TEXT, px=10, py=5, font=FSM).pack(side="left", padx=(0, 8))
    FlatBtn(row, "Deselect All", app._sys_none,
            bg=CARD2, fg=TEXT, px=10, py=5, font=FSM).pack(side="left", padx=(0, 8))
    FlatBtn(row, "▶ Run System Clean", app._run_system,
            bg=ACCENT, fg=BG, px=14, py=6).pack(side="left")

    app._sys_scroll = ScrollFrame(page, bg=BG)
    app._sys_scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))
