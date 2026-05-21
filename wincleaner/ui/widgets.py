"""Reusable Tkinter widgets."""

import datetime
import tkinter as tk
from tkinter import ttk

from wincleaner.ui.theme import (
    ACCENT, AMBER, BG, BORDER, CARD, CARD2, DIM, F, FB, FBIG, FH, FSM, FXSM,
    FM, GREEN, MUTE, RED, SURF, TEXT,
)

class FlatBtn(tk.Label):
    """Flat clickable label that acts as a button."""
    def __init__(self, parent, text, cmd, bg=ACCENT, fg=BG,
                 px=16, py=7, font=FB, **kw):
        super().__init__(parent, text=text, bg=bg, fg=fg,
                         font=font, padx=px, pady=py,
                         cursor="hand2", **kw)
        self._bg  = bg
        self._hov = self._darken(bg)
        self.bind("<Button-1>", lambda _e: cmd())
        self.bind("<Enter>",    lambda _e: self.config(bg=self._hov))
        self.bind("<Leave>",    lambda _e: self.config(bg=self._bg))

    @staticmethod
    def _darken(h: str) -> str:
        r = max(0, int(h[1:3], 16) - 28)
        g = max(0, int(h[3:5], 16) - 28)
        b = max(0, int(h[5:7], 16) - 28)
        return f"#{r:02x}{g:02x}{b:02x}"


class Toggle(tk.Canvas):
    """iOS-style toggle switch."""
    W, H = 38, 20

    def __init__(self, parent, var: tk.BooleanVar,
                 on_change: callable = None, **kw):
        super().__init__(parent, width=self.W, height=self.H,
                         bg=parent["bg"], highlightthickness=0,
                         cursor="hand2", **kw)
        self._var  = var
        self._cb   = on_change
        self.bind("<Button-1>", self._toggle)
        var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _toggle(self, _=None):
        self._var.set(not self._var.get())
        if self._cb:
            self._cb(self._var.get())

    def _draw(self):
        self.delete("all")
        on   = self._var.get()
        col  = GREEN if on else MUTE
        r    = self.H // 2
        # track
        self.create_oval(0, 0, self.H, self.H, fill=col, outline="")
        self.create_oval(self.W - self.H, 0, self.W, self.H,
                         fill=col, outline="")
        self.create_rectangle(r, 0, self.W - r, self.H,
                               fill=col, outline="")
        # knob
        kx = (self.W - self.H + 2) if on else 2
        self.create_oval(kx, 2, kx + self.H - 4, self.H - 2,
                         fill="white", outline="")


class CardFrame(tk.Frame):
    def __init__(self, parent, bg=CARD, border=BORDER, **kw):
        super().__init__(parent, bg=bg, highlightthickness=1,
                         highlightbackground=border, **kw)


class AccentStrip(CardFrame):
    def __init__(self, parent, title: str, subtitle: str = "",
                 accent: str = ACCENT, **kw):
        super().__init__(parent, bg=CARD, **kw)
        strip = tk.Frame(self, bg=accent, width=4)
        strip.pack(side="left", fill="y")
        body = tk.Frame(self, bg=CARD)
        body.pack(side="left", fill="both", expand=True)
        tk.Label(body, text=title, bg=CARD, fg=TEXT,
                 font=FB).pack(anchor="w", padx=14, pady=(12, 2))
        if subtitle:
            tk.Label(body, text=subtitle, bg=CARD, fg=DIM,
                     font=FSM, justify="left", wraplength=820).pack(
                         anchor="w", padx=14, pady=(0, 10))


class Badge(tk.Label):
    def __init__(self, parent, text: str, fg: str = TEXT, bg: str = CARD2,
                 **kw):
        super().__init__(parent, text=text, bg=bg, fg=fg,
                         font=FSM, padx=8, pady=2, **kw)


class SectionTitle(tk.Frame):
    def __init__(self, parent, title: str, subtitle: str = "",
                 action=None, action_text: str = "", **kw):
        super().__init__(parent, bg=BG, **kw)
        left = tk.Frame(self, bg=BG)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, bg=BG, fg=TEXT,
                 font=FBIG).pack(anchor="w")
        if subtitle:
            tk.Label(left, text=subtitle, bg=BG, fg=DIM,
                     font=F, justify="left", wraplength=860).pack(
                         anchor="w", pady=(2, 0))
        if action:
            FlatBtn(self, action_text, action, bg=ACCENT, fg=BG,
                    px=14, py=6).pack(side="right")


class StatCard(tk.Frame):
    def __init__(self, parent, title: str, value: str = "—",
                 color: str = ACCENT, **kw):
        super().__init__(parent, bg=CARD,
                         highlightthickness=1, highlightbackground=BORDER, **kw)
        tk.Frame(self, bg=color, height=3).pack(fill="x")
        body = tk.Frame(self, bg=CARD)
        body.pack(fill="both", expand=True)
        self._lbl = tk.Label(body, text=value, bg=CARD, fg=color,
                             font=("Segoe UI", 20, "bold"))
        self._lbl.pack(pady=(14, 2))
        tk.Label(body, text=title, bg=CARD, fg=DIM, font=FSM).pack(pady=(0, 12))

    def set(self, v): self._lbl.config(text=str(v))


class ScrollFrame(tk.Frame):
    """A frame with a vertical scrollbar inside a Canvas."""
    def __init__(self, parent, bg=BG, **kw):
        super().__init__(parent, bg=bg, **kw)
        self._cvs = tk.Canvas(self, bg=bg, highlightthickness=0)
        self._sb  = ttk.Scrollbar(self, orient="vertical",
                                   command=self._cvs.yview)
        self.inner = tk.Frame(self._cvs, bg=bg)
        self._win  = self._cvs.create_window(
            (0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner)
        self._cvs.bind("<Configure>", self._on_canvas)
        self._cvs.configure(yscrollcommand=self._sb.set)
        self._cvs.pack(side="left", fill="both", expand=True)
        self._sb.pack(side="right", fill="y")
        self._cvs.bind_all("<MouseWheel>", self._scroll)
        self._cvs.bind_all("<Button-4>", self._scroll_linux)
        self._cvs.bind_all("<Button-5>", self._scroll_linux)
        self.register_mousewheel(self.inner)

    def register_mousewheel(self, widget):
        self._bind_mousewheel(widget)
        for child in widget.winfo_children():
            self.register_mousewheel(child)

    def _bind_mousewheel(self, widget):
        widget.bind("<MouseWheel>", self._scroll)
        widget.bind("<Button-4>", self._scroll_linux)
        widget.bind("<Button-5>", self._scroll_linux)

    def _on_inner(self, _):
        self._cvs.configure(scrollregion=self._cvs.bbox("all"))

    def _on_canvas(self, e):
        self._cvs.itemconfig(self._win, width=e.width)

    def _scroll(self, e):
        if not e.delta or not self._widget_in_scope(getattr(e, "widget", None)):
            return "break"
        steps = int(-e.delta / 120)
        if steps == 0:
            steps = -1 if e.delta > 0 else 1
        self._cvs.yview_scroll(steps, "units")
        return "break"

    def _scroll_linux(self, e):
        if not self._widget_in_scope(getattr(e, "widget", None)):
            return "break"
        self._cvs.yview_scroll(-1 if e.num == 4 else 1, "units")
        return "break"

    def _widget_in_scope(self, widget):
        while widget is not None:
            if widget is self or widget is self._cvs or widget is self.inner:
                return True
            widget = getattr(widget, "master", None)
        return False


class LogPane(tk.Frame):
    _COLORS = {"info": DIM, "ok": GREEN, "warn": AMBER, "error": RED}

    def __init__(self, parent, **kw):
        super().__init__(parent, bg=SURF, **kw)
        hdr = tk.Frame(self, bg=SURF)
        hdr.pack(fill="x", padx=14, pady=(14, 8))
        left = tk.Frame(hdr, bg=SURF)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text="Activity Log", bg=SURF, fg=TEXT,
                 font=FB).pack(anchor="w")
        tk.Label(left, text="Live actions, clean results, and scan progress.",
                 bg=SURF, fg=DIM, font=FSM).pack(anchor="w", pady=(2, 0))
        FlatBtn(hdr, "Clear", self.clear, bg=CARD,
                fg=TEXT, px=10, py=4, font=FSM).pack(side="right")

        self._txt = tk.Text(self, bg=SURF, fg=TEXT, font=FM, relief="flat",
                            state="disabled", wrap="word",
                            highlightthickness=0, bd=0,
                            padx=12, pady=10, insertbackground=TEXT)
        sb = ttk.Scrollbar(self, command=self._txt.yview)
        self._txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._txt.pack(fill="both", expand=True, padx=(14, 8), pady=(0, 14))
        for tag, col in self._COLORS.items():
            self._txt.tag_config(tag, foreground=col)

    def log(self, msg: str, level: str = "info"):
        self._txt.config(state="normal")
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self._txt.insert("end", f"[{ts}] {msg}\n", level)
        self._txt.see("end")
        self._txt.config(state="disabled")

    def clear(self):
        self._txt.config(state="normal")
        self._txt.delete("1.0", "end")
        self._txt.config(state="disabled")

