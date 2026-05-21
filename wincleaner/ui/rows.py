"""Per-app and system-category list row widgets."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox

from wincleaner.engine import AppEntry, fmt_size
from wincleaner.ui.theme import (
    ACCENT, AMBER, BG, BORDER, CARD, CARD2, DIM, F, FB, FM, FSM, FXSM,
    GREEN, MUTE, RED, SURF, TEXT,
)
from wincleaner.ui.widgets import Badge, CardFrame, FlatBtn, Toggle

class AppRow(tk.Frame):
    def __init__(self, parent, app: AppEntry, override: dict,
                 on_change: callable, **kw):
        super().__init__(parent, bg=CARD,
                         highlightthickness=1, highlightbackground=BORDER, **kw)
        self.app        = app
        self._on_change = on_change
        self._expanded  = False

        hdr = tk.Frame(self, bg=CARD)
        hdr.pack(fill="x", padx=14, pady=(12, 8))

        self._arrow = tk.Label(hdr, text="▶", bg=CARD, fg=DIM,
                               font=FSM, cursor="hand2")
        self._arrow.pack(side="left", padx=(0, 10), pady=2)
        self._arrow.bind("<Button-1>", lambda _: self._toggle())

        info = tk.Frame(hdr, bg=CARD)
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=app.display_name, bg=CARD, fg=TEXT,
                 font=FB, anchor="w").pack(anchor="w")

        meta = tk.Frame(info, bg=CARD)
        meta.pack(anchor="w", pady=(5, 0))
        if app.version:
            Badge(meta, f"Version {app.version}", fg=TEXT, bg=CARD2).pack(
                side="left", padx=(0, 6))
        if app.publisher:
            Badge(meta, app.publisher, fg=DIM, bg=CARD).pack(side="left", padx=(0, 6))
        if app.targets:
            Badge(meta, f"{len(app.targets)} cache paths", fg=ACCENT, bg=CARD2).pack(side="left")

        right = tk.Frame(hdr, bg=CARD)
        right.pack(side="right")
        if app.size_mb > 0:
            Badge(right, f"{app.size_mb} MB", fg=AMBER, bg=CARD2).pack(side="right", padx=(6, 0))
        if app.publisher:
            Badge(right, "Installed app", fg=DIM, bg=CARD).pack(side="right")

        self._do_cache     = tk.BooleanVar(value=override.get("do_cache",     False))
        self._do_data      = tk.BooleanVar(value=override.get("do_data",      False))
        self._do_uninstall = tk.BooleanVar(value=override.get("do_uninstall", False))
        self._do_reinstall = tk.BooleanVar(value=override.get("do_reinstall", False))

        act_row = tk.Frame(self, bg=CARD)
        act_row.pack(fill="x", padx=14, pady=(0, 10))

        for idx, (label, var, col) in enumerate([
            ("Cache Only",    self._do_cache,     ACCENT),
            ("Full Data",     self._do_data,      AMBER),
            ("Uninstall",     self._do_uninstall, RED),
            ("Reinstall",     self._do_reinstall, GREEN),
        ]):
            cell = tk.Frame(act_row, bg=CARD2,
                            highlightthickness=1, highlightbackground=BORDER)
            cell.grid(row=0, column=idx, padx=(0 if idx == 0 else 8, 0), sticky="ew")

            act_row.grid_columnconfigure(idx, weight=1)
            tk.Label(cell, text=label, bg=CARD2, fg=TEXT,
                     font=FSM).pack(anchor="w", padx=10, pady=(8, 0))
            tk.Label(cell,
                     text={ACCENT: "Fast clean", AMBER: "Keep data", RED: "Remove app", GREEN: "Fresh install"}[col],
                     bg=CARD2, fg=DIM, font=FXSM).pack(anchor="w", padx=10, pady=(0, 4))
            Toggle(cell, var,
                   on_change=lambda _v, _a=app: on_change(_a)).pack(anchor="e", padx=10, pady=(0, 8))

        self._detail = CardFrame(self, bg=CARD2)

        tk.Label(self._detail, text="Auto-detected paths",
                 bg=CARD2, fg=TEXT, font=FB).pack(
                     anchor="w", padx=14, pady=(10, 0))
        tk.Label(self._detail, text="These locations are discovered from Windows app storage conventions and can be cleaned safely when selected.",
                 bg=CARD2, fg=DIM, font=FSM, wraplength=820, justify="left").pack(
                     anchor="w", padx=14, pady=(2, 8))

        if app.targets:
            for t in app.targets[:10]:
                row = tk.Frame(self._detail, bg=CARD2)
                row.pack(fill="x", padx=14, pady=3)
                tk.Label(row, text="📁", bg=CARD2, fg=ACCENT, font=F).pack(side="left")
                body = tk.Frame(row, bg=CARD2)
                body.pack(side="left", fill="x", expand=True, padx=8)
                tk.Label(body, text=t.path, bg=CARD2, fg=TEXT, font=FM,
                         anchor="w", justify="left", wraplength=780).pack(anchor="w")
                if t.size_bytes:
                    Badge(row, fmt_size(t.size_bytes), fg=AMBER, bg=CARD).pack(side="right")
        else:
            tk.Label(self._detail,
                     text="No cache paths were auto-detected on this machine.",
                     bg=CARD2, fg=MUTE, font=FSM).pack(
                         anchor="w", padx=14, pady=(0, 8))

        ri = tk.Frame(self._detail, bg=CARD2)
        ri.pack(fill="x", padx=14, pady=(8, 12))
        tk.Label(ri, text="Reinstaller executable", bg=CARD2,
                 fg=TEXT, font=FB).pack(anchor="w")
        tk.Label(ri, text="Optional: point to the app installer if you want reinstall steps to be included.",
                 bg=CARD2, fg=DIM, font=FSM).pack(anchor="w", pady=(2, 6))
        picker = tk.Frame(ri, bg=CARD2)
        picker.pack(fill="x")
        self._ri_var = tk.StringVar(value=override.get("reinstall_path", ""))
        tk.Entry(picker, textvariable=self._ri_var, bg=SURF, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=FM,
                 width=46, highlightthickness=1,
                 highlightbackground=BORDER).pack(
                     side="left", ipady=6, fill="x", expand=True)
        FlatBtn(picker, "Browse", self._browse_installer,
                bg=ACCENT, fg=BG, px=10, py=5, font=FSM).pack(side="left", padx=8)
        FlatBtn(picker, "Paste", self._paste_installer,
            bg=CARD2, fg=TEXT, px=8, py=5, font=FSM).pack(side="left", padx=(4,0))
        self._ri_var.trace_add("write", lambda *_: on_change(app))

        tk.Frame(self._detail, bg=CARD2, height=8).pack()

    # ── helpers ───────────────────────────────────────────────────────────────

    def _toggle(self):
        self._expanded = not self._expanded
        self._arrow.config(text="▼" if self._expanded else "▶")
        if self._expanded:
            self._detail.pack(fill="x")
        else:
            self._detail.pack_forget()

    def _browse_installer(self):
        path = filedialog.askopenfilename(
            filetypes=[("Executables", "*.exe"), ("All files", "*.*")])
        if path:
            self._ri_var.set(path.replace("/", "\\"))

    def _paste_installer(self):
        try:
            txt = self._detail.clipboard_get()
            if os.path.isfile(txt):
                self._ri_var.set(txt)
            else:
                messagebox.showinfo("Paste Installer", "Clipboard does not contain a valid file path.")
        except Exception:
            messagebox.showinfo("Paste Installer", "Could not read clipboard content.")

    def get_override(self) -> dict:
        return {
            "do_cache":       self._do_cache.get(),
            "do_data":        self._do_data.get(),
            "do_uninstall":   self._do_uninstall.get(),
            "do_reinstall":   self._do_reinstall.get(),
            "reinstall_path": self._ri_var.get(),
        }

    def apply_to_app(self):
        o = self.get_override()
        self.app.do_cache       = o["do_cache"]
        self.app.do_data        = o["do_data"]
        self.app.do_uninstall   = o["do_uninstall"]
        self.app.do_reinstall   = o["do_reinstall"]
        self.app.reinstall_path = o["reinstall_path"]

# ── System category row widget ────────────────────────────────────────────────

class SysCatRow(tk.Frame):
    def __init__(self, parent, category: str,
                 targets: list, enabled: bool,
                 on_change: callable, **kw):
        super().__init__(parent, bg=CARD,
                         highlightthickness=1, highlightbackground=BORDER, **kw)
        self.category = category

        hdr = tk.Frame(self, bg=CARD)
        hdr.pack(fill="x", padx=14, pady=(12, 10))

        self._var = tk.BooleanVar(value=enabled)
        Toggle(hdr, self._var,
               on_change=lambda v: on_change(category, v)).pack(
                   side="left", padx=(0, 10), pady=2)

        info = tk.Frame(hdr, bg=CARD)
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=category, bg=CARD, fg=TEXT,
                 font=FB).pack(anchor="w")
        tk.Label(info, text="Built-in Windows targets and app caches that can be cleaned safely when selected.",
                 bg=CARD, fg=DIM, font=FSM).pack(anchor="w", pady=(2, 0))

        total = sum(t.size_bytes for t in targets)
        if total:
            Badge(hdr, fmt_size(total), fg=ACCENT, bg=CARD2).pack(side="right")

        for t in targets:
            row = tk.Frame(self, bg=CARD2,
                           highlightthickness=1, highlightbackground=BORDER)
            row.pack(fill="x", padx=14, pady=4)
            icon = "⚡" if t.kind == "action" else "📁"
            sz   = f"   {fmt_size(t.size_bytes)}" if t.size_bytes else ""
            tk.Label(row, text=icon, bg=CARD2, fg=ACCENT, font=F).pack(side="left", padx=10, pady=10)
            body = tk.Frame(row, bg=CARD2)
            body.pack(side="left", fill="x", expand=True, pady=10)
            tk.Label(body,
                     text=t.label,
                     bg=CARD2, fg=TEXT, font=FM,
                     anchor="w", justify="left", wraplength=720).pack(anchor="w")
            if sz:
                tk.Label(body, text=sz.strip(), bg=CARD2, fg=DIM,
                         font=FSM, anchor="w").pack(anchor="w", pady=(2, 0))

        tk.Frame(self, bg=CARD, height=6).pack()

    def is_enabled(self) -> bool:
        return self._var.get()

