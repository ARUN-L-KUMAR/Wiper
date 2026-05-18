"""System cleaner page."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QCheckBox, QGroupBox,
    QScrollArea, QFrame, QMessageBox, QLabel,
)
from PyQt6.QtCore import Qt

from widgets.common import ActionButton, SectionHeader, ProgressCard, StatCard


class SystemCleanerPage(QWidget):
    """System-wide cleaning options and advanced tools."""

    CLEANING_OPTIONS = [
        ("system_temp", "Windows Temp Files"),
        ("user_temp", "User Temp Files"),
        ("prefetch", "Prefetch Data"),
        ("recycle_bin", "Recycle Bin"),
        ("event_logs", "Event Logs"),
        ("windows_update_cache", "Windows Update Cache"),
        ("delivery_optimization", "Delivery Optimization Cache"),
        ("thumbnail_cache", "Thumbnail Cache"),
        ("memory_dumps", "Memory Dumps"),
        ("dns_cache", "DNS Cache"),
    ]

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self._checkboxes = {}
        self._setup_ui()

    def _setup_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        layout.addWidget(SectionHeader("System Cleaner", "Clean Windows temp files, caches, and system junk"))

        # Junk analyzer
        analyzer_row = QHBoxLayout()
        self.junk_card = StatCard("Estimated Junk", "Scanning...", "")
        analyzer_row.addWidget(self.junk_card)
        self.btn_analyze = ActionButton("Analyze Junk", "secondary")
        self.btn_analyze.clicked.connect(self._analyze_junk)
        analyzer_row.addWidget(self.btn_analyze)
        analyzer_row.addStretch()
        layout.addLayout(analyzer_row)

        # Cleaning options
        options_group = QGroupBox("Cleaning Options")
        options_layout = QVBoxLayout(options_group)
        config = self.services.get("config")

        for key, label in self.CLEANING_OPTIONS:
            chk = QCheckBox(label)
            if config:
                chk.setChecked(config.get(f"cleaning.{key}", False))
            self._checkboxes[key] = chk
            options_layout.addWidget(chk)
        layout.addWidget(options_group)

        # Advanced tools
        advanced_group = QGroupBox("Advanced Tools")
        adv_layout = QHBoxLayout(advanced_group)
        self.btn_duplicates = ActionButton("Find Duplicates", "secondary")
        self.btn_duplicates.clicked.connect(self._find_duplicates)
        self.btn_large = ActionButton("Large Files", "secondary")
        self.btn_large.clicked.connect(self._find_large_files)
        self.btn_shortcuts = ActionButton("Broken Shortcuts", "secondary")
        self.btn_shortcuts.clicked.connect(self._find_shortcuts)
        self.btn_empty = ActionButton("Empty Folders", "secondary")
        self.btn_empty.clicked.connect(self._clean_empty)
        adv_layout.addWidget(self.btn_duplicates)
        adv_layout.addWidget(self.btn_large)
        adv_layout.addWidget(self.btn_shortcuts)
        adv_layout.addWidget(self.btn_empty)
        layout.addWidget(advanced_group)

        self.progress = ProgressCard("Cleaning...")
        self.progress.hide()
        layout.addWidget(self.progress)

        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        layout.addWidget(self.result_label)

        # Action buttons
        btn_row = QHBoxLayout()
        self.btn_clean = ActionButton("Start System Clean", "primary")
        self.btn_clean.clicked.connect(self._start_clean)
        btn_row.addWidget(self.btn_clean)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addStretch()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _get_options(self) -> dict:
        options = {key: chk.isChecked() for key, chk in self._checkboxes.items()}
        config = self.services.get("config")
        if config:
            for key, val in options.items():
                config.set(f"cleaning.{key}", val, save=False)
            config.save()
        return options

    def _start_clean(self):
        safety = self.services.get("safety")
        if safety and safety.restore_point_enabled:
            reply = QMessageBox.question(
                self, "Create Restore Point",
                "Create a system restore point before cleaning?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                success, msg = safety.create_restore_point()
                if not success:
                    QMessageBox.warning(self, "Restore Point", msg)

        engine = self.services.get("cleaning")
        if engine and self.worker:
            options = self._get_options()
            self.progress.show()
            self.btn_clean.setEnabled(False)
            engine.set_progress_callback(lambda c, t, m: self.progress.set_progress(int(c / max(t, 1) * 100), m))
            self.worker.run(
                engine.clean_system, options,
                on_finished=self._on_clean_done,
            )

    def _on_clean_done(self, result):
        self.progress.hide()
        self.btn_clean.setEnabled(True)
        freed = result.get("total_freed_formatted", "0 B")
        errors = len(result.get("errors", []))
        self.result_label.setText(f"System cleanup complete! Freed: {freed}. Errors: {errors}")

    def _analyze_junk(self):
        engine = self.services.get("cleaning")
        if engine and self.worker:
            from utils.file_utils import format_size
            self.worker.run(
                engine.analyze_junk,
                on_finished=lambda r: self.junk_card.set_value(
                    format_size(r.get("total_size", 0))
                ),
            )

    def _find_duplicates(self):
        from utils.file_utils import find_duplicates, format_size
        import os
        paths = [
            os.environ.get("USERPROFILE", ""),
            os.path.join(os.environ.get("USERPROFILE", ""), "Downloads"),
        ]
        if self.worker:
            self.worker.run(
                find_duplicates, paths,
                on_finished=lambda d: self.result_label.setText(
                    f"Found {len(d)} duplicate groups"
                ),
            )

    def _find_large_files(self):
        from utils.file_utils import find_large_files, format_size
        import os
        path = os.environ.get("USERPROFILE", "C:\\")
        if self.worker:
            def scan():
                files = find_large_files(path, 100)
                return files[:20]
            self.worker.run(
                scan,
                on_finished=lambda files: self.result_label.setText(
                    "\n".join(f"{format_size(s)} - {p}" for p, s in (files or [])[:10]) or "No large files found"
                ),
            )

    def _find_shortcuts(self):
        engine = self.services.get("cleaning")
        if engine and self.worker:
            self.worker.run(
                engine.find_broken_shortcuts,
                on_finished=lambda broken: self.result_label.setText(
                    f"Found {len(broken or [])} broken shortcuts"
                ),
            )

    def _clean_empty(self):
        import os
        engine = self.services.get("cleaning")
        path = os.path.join(os.environ.get("USERPROFILE", ""), "Downloads")
        if engine and self.worker:
            self.worker.run(
                engine.clean_empty_folders, path,
                on_finished=lambda r: self.result_label.setText(
                    f"Removed {r[0]} empty folders"
                ),
            )
