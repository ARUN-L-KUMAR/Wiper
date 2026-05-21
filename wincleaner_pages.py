"""Coordinator for page modules in WinCleaner."""

import tkinter as tk

from wincleaner_theme import ACCENT, BG, BORDER, CARD, DIM, SURF, TEXT
from wincleaner_page_dashboard import build_dashboard
from wincleaner_page_system import build_system
from wincleaner_page_apps import build_apps
from wincleaner_page_settings import build_settings


def build_all_pages(app):
    app._pages = {}
    for key in ("dashboard", "system", "apps", "settings"):
        app._pages[key] = tk.Frame(app._content, bg=BG)

    build_dashboard(app, app._pages["dashboard"])
    build_system(app, app._pages["system"])
    build_apps(app, app._pages["apps"])
    build_settings(app, app._pages["settings"])


def show_page(app, key: str):
    for page in app._pages.values():
        page.pack_forget()

    app._pages[key].pack(fill="both", expand=True)
    app._current_page = key

    for nav_key, parts in app._nav_btns.items():
        inner, accent, body = parts
        active = nav_key == key
        inner.config(bg=CARD if active else SURF,
                     highlightbackground=ACCENT if active else BORDER)
        accent.config(bg=ACCENT if active else SURF)
        body.config(bg=CARD if active else SURF)
        for child in body.winfo_children():
            if isinstance(child, tk.Label):
                child.config(
                    bg=body["bg"],
                    fg=TEXT if active and child is body.winfo_children()[0] else (TEXT if active else DIM),
                )
