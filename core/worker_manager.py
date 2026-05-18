"""Background worker manager for async operations."""

from PyQt6.QtCore import QThreadPool, QRunnable, pyqtSignal, QObject, QThread
from typing import Callable, Any, Optional
import traceback


class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)


class Worker(QRunnable):
    """Generic background worker."""

    def __init__(self, fn: Callable, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(result)
        except Exception as e:
            self.signals.error.emit(f"{e}\n{traceback.format_exc()}")


class WorkerManager:
    """Manages thread pool for background tasks."""

    def __init__(self, max_threads: int = 4):
        self.pool = QThreadPool.globalInstance()
        self.pool.setMaxThreadCount(max_threads)
        self._active_workers: list = []

    def run(self, fn: Callable, on_finished=None, on_error=None, on_progress=None, *args, **kwargs) -> Worker:
        worker = Worker(fn, *args, **kwargs)
        if on_finished:
            worker.signals.finished.connect(on_finished)
        if on_error:
            worker.signals.error.connect(on_error)
        if on_progress:
            worker.signals.progress.connect(on_progress)
        self.pool.start(worker)
        self._active_workers.append(worker)
        return worker

    def wait_for_done(self, timeout_ms: int = 30000) -> bool:
        return self.pool.waitForDone(timeout_ms)

    @property
    def active_count(self) -> int:
        return self.pool.activeThreadCount()
