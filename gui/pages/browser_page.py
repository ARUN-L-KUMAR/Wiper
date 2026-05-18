"""Browser cleaner page."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QCheckBox, QGroupBox,
    QScrollArea, QFrame, QMessageBox, QLabel,
)
from PyQt6.QtCore import Qt

from widgets.common import ActionButton, SectionHeader, ProgressCard, StatCard


class BrowserCleanerPage(QWidget):
    """Browser data cleaning interface."""

    BROWSER_OPTIONS = [
        ("cache", "Cache"),
        ("cookies", "Cookies"),
        ("history", "History"),
        ("sessions", "Sessions"),
        ("downloads", "Downloads History"),
        ("autofill", "Autofill Data"),
        ("extension_cache", "Extension Cache"),
    ]

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self._browser_checks = {}
        self._option_checks = {}
        self._setup_ui()

    def _setup_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        layout.addWidget(SectionHeader("Browser Cleaner", "Clean cache, cookies, and browsing data"))

        # Summary
        summary_row = QHBoxLayout()
        self.total_junk = StatCard("Total Browser Junk", "0 B")
        summary_row.addWidget(self.total_junk)
        self.btn_analyze = ActionButton("Analyze", "secondary")
        self.btn_analyze.clicked.connect(lambda: self._analyze(force=True))
        summary_row.addWidget(self.btn_analyze)
        summary_row.addStretch()
        layout.addLayout(summary_row)

        # Browser selection
        browser_group = QGroupBox("Select Browsers")
        browser_layout = QVBoxLayout(browser_group)
        self.browser_list_layout = QVBoxLayout()
        browser_layout.addLayout(self.browser_list_layout)
        layout.addWidget(browser_group)

        # Options
        options_group = QGroupBox("Data to Clean")
        options_layout = QVBoxLayout(options_group)
        for key, label in self.BROWSER_OPTIONS:
            chk = QCheckBox(label)
            chk.setChecked(key == "cache")
            self._option_checks[key] = chk
            options_layout.addWidget(chk)
        layout.addWidget(options_group)

        self.progress = ProgressCard("Cleaning browsers...")
        self.progress.hide()
        layout.addWidget(self.progress)

        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        layout.addWidget(self.result_label)

        btn_row = QHBoxLayout()
        self.btn_clean_selected = ActionButton("Clean Selected", "primary")
        self.btn_clean_selected.clicked.connect(self._clean_selected)
        self.btn_clean_all = ActionButton("Clean All Browsers", "secondary")
        self.btn_clean_all.clicked.connect(self._clean_all)
        btn_row.addWidget(self.btn_clean_selected)
        btn_row.addWidget(self.btn_clean_all)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addStretch()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

        self._load_browsers()

    def _load_browsers(self):
        while self.browser_list_layout.count():
            item = self.browser_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._browser_checks.clear()

        browser = self.services.get("browser")
        if not browser:
            return

        for b in browser.get_installed_browsers():
            row = QHBoxLayout()
            chk = QCheckBox(f"{b['name']} ({b['cache_size_formatted']})")
            chk.setChecked(True)
            chk.setProperty("browser_id", b["id"])
            self._browser_checks[b["id"]] = chk
            row.addWidget(chk)
            status = "Running" if b.get("is_running") else "Stopped"
            row.addWidget(QLabel(status))
            row.addStretch()
            wrapper = QWidget()
            wrapper.setLayout(row)
            self.browser_list_layout.addWidget(wrapper)

    def _get_options(self) -> dict:
        return {key: chk.isChecked() for key, chk in self._option_checks.items()}

    def _clean_selected(self):
        browser_svc = self.services.get("browser")
        if not browser_svc or not self.worker:
            return

        selected = [bid for bid, chk in self._browser_checks.items() if chk.isChecked()]
        if not selected:
            QMessageBox.information(self, "Info", "No browsers selected.")
            return

        options = self._get_options()
        self.progress.show()

        def clean_multiple():
            total = {"total_freed": 0, "errors": []}
            for bid in selected:
                result = browser_svc.clean_browser(bid, options)
                total["total_freed"] += result.get("total_freed", 0)
                total["errors"].extend(result.get("errors", []))
            from utils.file_utils import format_size
            total["total_freed_formatted"] = format_size(total["total_freed"])
            return total

        self.worker.run(clean_multiple, on_finished=self._on_clean_done)

    def _clean_all(self):
        browser_svc = self.services.get("browser")
        if browser_svc and self.worker:
            self.progress.show()
            options = self._get_options()
            self.worker.run(
                browser_svc.clean_all_browsers, options,
                on_finished=self._on_clean_done,
            )

    def _on_clean_done(self, result):
        self.progress.hide()
        freed = result.get("total_freed_formatted", "0 B")
        self.result_label.setText(f"Browser cleanup complete! Freed: {freed}")
        self._load_browsers()

    def _analyze(self, force: bool = False):
        browser = self.services.get("browser")
        if not browser:
            return
        if force and self.worker:
            self.btn_analyze.setEnabled(False)
            self.worker.run(
                lambda: browser.analyze_browser_junk(force=True),
                on_finished=self._on_analyze_done,
                on_error=lambda e: self.btn_analyze.setEnabled(True),
            )
            return
        junk = browser.analyze_browser_junk()
        self.total_junk.set_value(junk.get("total_formatted", "0 B"))

    def _on_analyze_done(self, junk):
        self.btn_analyze.setEnabled(True)
        self.total_junk.set_value(junk.get("total_formatted", "0 B"))
        self._load_browsers()

    def showEvent(self, event):
        super().showEvent(event)
        self._analyze(force=False)
        self._load_browsers()
