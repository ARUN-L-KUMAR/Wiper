"""Orchestrates a full cleaning run."""

import os
from typing import Callable, List

from .apps import reinstall_app, uninstall_app
from .cleaners import (
    clean_recycle_bin, clear_event_logs, dism_cleanup, flush_dns,
    firefox_cache_clean, optimize_ram, remove_folder_contents, remove_path,
)
from .constants import APPDATA, LOCALAPPDATA
from .models import AppEntry, CleanResult, CleanTarget
from .targets import get_system_targets
from .utils import fmt_size


class CleanSession:
    """
    Orchestrates one full cleaning run.
    All output goes through log_cb(message: str, level: str)
    where level ∈ {'info', 'ok', 'warn', 'error'}.
    """

    def __init__(self, log_cb: Callable):
        self.log = log_cb
        self.results: List[CleanResult] = []
        self.total_freed = 0

    def _record(self, label: str, freed: int, error: str = "") -> None:
        ok = not bool(error)
        self.results.append(CleanResult(label, ok, freed, error))
        self.total_freed += freed
        if ok:
            self.log(f"  ✓  {label}  ({fmt_size(freed)} freed)", "ok")
        else:
            self.log(f"  ✗  {label}  — {error}", "error")

    def _run_target(self, t: CleanTarget) -> None:
        self.log(f"  ➜  {t.label}", "info")
        if t.kind == "folder_contents":
            self._record(t.label, *remove_folder_contents(t.path))
        elif t.kind == "path":
            self._record(t.label, *remove_path(t.path))
        elif t.kind == "firefox_cache":
            self._record(t.label, *firefox_cache_clean(t.path))
        elif t.kind == "action":
            label = t.label
            if "Recycle" in label:
                self._record(label, *clean_recycle_bin())
            elif "Event Log" in label or "wevtutil" in label:
                self._record(label, *clear_event_logs())
            elif "DNS" in label or "flushdns" in label:
                self._record(label, *flush_dns())
            elif "RAM" in label or "working set" in label.lower():
                self._record(label, *optimize_ram())
            elif "DISM" in label or "WinSxS" in label:
                self._record(label, *dism_cleanup())
            else:
                self.log(f"  ⚠  Unknown action skipped: {label}", "warn")

    def clean_system(self, selected: dict, custom_paths: List[str] = None) -> None:
        sys_targets = get_system_targets(custom_paths or [])
        for cat, enabled in selected.items():
            if not enabled:
                continue
            tlist = sys_targets.get(cat)
            if not tlist:
                continue
            self.log(f"\n── {cat} {'─' * (40 - len(cat))}", "info")
            for t in tlist:
                self._run_target(t)

    def clean_app(self, app: AppEntry) -> None:
        self.log(
            f"\n── App: {app.display_name} {'─' * (36 - len(app.display_name))}",
            "info")
        if app.do_cache:
            if app.targets:
                for t in app.targets:
                    self._run_target(t)
            else:
                self.log("  ⚠  No cache paths detected for this app.", "warn")
        if app.do_data:
            for base in (LOCALAPPDATA, APPDATA):
                for hint in (app.display_name, app.display_name.split()[0]):
                    p = os.path.join(base, hint)
                    if os.path.isdir(p):
                        self._record(f"Full data: {p}",
                                     *remove_folder_contents(p))
        if app.do_uninstall:
            uninstall_app(app, self.log)
        if app.do_reinstall:
            reinstall_app(app, self.log)

    def summary(self) -> str:
        ok = sum(1 for r in self.results if r.success)
        fail = sum(1 for r in self.results if not r.success)
        return (f"Finished — {ok} tasks OK, {fail} failed.  "
                f"Total freed: {fmt_size(self.total_freed)}")
