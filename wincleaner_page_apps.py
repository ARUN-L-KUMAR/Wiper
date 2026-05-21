"""Apps page builder for WinCleaner."""

import tkinter as tk

from wincleaner_components import CardFrame, FlatBtn, ScrollFrame, SectionTitle
from wincleaner_theme import ACCENT, BG, BORDER, CARD, CARD2, DIM, F, FH, FSM, TEXT


def build_apps(app, page):
    hdr = SectionTitle(page,
                       "Installed Applications",
                       "Search for a program, inspect its cache paths, and choose the clean behavior you want.")
    hdr.pack(fill="x", padx=24, pady=(18, 8))
    FlatBtn(hdr, "▶ Run App Clean", app._run_apps,
            bg=ACCENT, fg=BG, px=14, py=6).pack(side="right")

    search = CardFrame(page, bg=CARD)
    search.pack(fill="x", padx=24, pady=(0, 10))
    search_row = tk.Frame(search, bg=CARD)
    search_row.pack(fill="x", padx=14, pady=12)
    tk.Label(search_row, text="🔍", bg=CARD, fg=DIM, font=F).pack(side="left", padx=(0, 8))
    app._search = tk.StringVar()
    app._search.trace_add("write", lambda *_: app._filter_apps())
    tk.Entry(search_row, textvariable=app._search, bg=CARD2, fg=TEXT,
             insertbackground=TEXT, relief="flat", font=F,
             width=28, highlightthickness=1,
             highlightbackground=BORDER).pack(side="left", fill="x", expand=True, ipady=6)

    filter_bar = tk.Frame(search, bg=CARD)
    filter_bar.pack(fill="x", padx=14, pady=(0, 12))
    app._flt = tk.StringVar(value="all")
    tk.Label(filter_bar, text="Filter", bg=CARD, fg=DIM, font=FSM).pack(side="left", padx=(0, 8))
    for lbl, val in [("All", "all"), ("Has Cache Paths", "cache"), ("Large apps  >100 MB", "large")]:
        chip = tk.Radiobutton(filter_bar, text=lbl, variable=app._flt, value=val,
                              bg=CARD, fg=DIM, selectcolor=CARD2,
                              activebackground=CARD, activeforeground=TEXT,
                              indicatoron=False, font=FSM,
                              padx=12, pady=6, bd=0,
                              command=app._filter_apps,
                              highlightthickness=1,
                              highlightbackground=BORDER)
        chip.pack(side="left", padx=(0, 10))

    hdr_controls = tk.Frame(search, bg=CARD)
    hdr_controls.pack(fill="x", padx=14, pady=(0, 8))
    tk.Label(hdr_controls, text="Apply to all:", bg=CARD, fg=DIM, font=FSM).pack(side="left", padx=(0, 8))

    app._all_cache_var = tk.BooleanVar(value=False)
    app._all_data_var = tk.BooleanVar(value=False)
    app._all_uninstall_var = tk.BooleanVar(value=False)
    app._all_reinstall_var = tk.BooleanVar(value=False)

    def _make_cb(parent, text, var, cb_fn):
        cb = tk.Checkbutton(parent, text=text, variable=var,
                            bg=CARD, fg=TEXT, selectcolor=CARD2,
                            activebackground=CARD, activeforeground=TEXT,
                            font=FSM, anchor="w")
        cb.pack(side="left", padx=(6, 8))
        var.trace_add("write", lambda *_: cb_fn(var.get()))
        return cb

    _make_cb(hdr_controls, "Cache", app._all_cache_var, lambda v: app._apply_select_all('do_cache', v))
    _make_cb(hdr_controls, "Full Data", app._all_data_var, lambda v: app._apply_select_all('do_data', v))
    _make_cb(hdr_controls, "Uninstall", app._all_uninstall_var, lambda v: app._apply_select_all('do_uninstall', v))
    _make_cb(hdr_controls, "Reinstall", app._all_reinstall_var, lambda v: app._apply_select_all('do_reinstall', v))

    app._all_master_var = tk.BooleanVar(value=False)

    def _master_cb(v):
        app._all_cache_var.set(v)
        app._all_data_var.set(v)
        app._all_uninstall_var.set(v)
        app._all_reinstall_var.set(v)

    _make_cb(hdr_controls, "All", app._all_master_var, _master_cb)

    app._app_scroll = ScrollFrame(page, bg=BG)
    app._app_scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))

    app._app_loading = tk.Label(app._app_scroll.inner,
                                text="Scanning installed applications…",
                                bg=BG, fg=DIM, font=FH)
    app._app_loading.pack(pady=60)
