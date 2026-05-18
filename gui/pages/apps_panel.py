"""Installed applications panel."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QComboBox, QLabel, QStackedWidget, QScrollArea,
    QGridLayout, QFrame, QMessageBox,
)
from PyQt6.QtCore import Qt, pyqtSignal

from widgets.common import SearchBar, ActionButton, AppCard, SectionHeader, ProgressCard


class AppsPanelPage(QWidget):
    """Panel for browsing and managing installed applications."""

    app_selected = pyqtSignal(dict)

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self._apps = []
        self._filtered = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        layout.addWidget(SectionHeader("Installed Applications", "Auto-detected from registry, Program Files, and AppData"))

        # Toolbar
        toolbar = QHBoxLayout()
        self.search = SearchBar("Search applications...")
        self.search.search_changed.connect(self._filter_apps)
        toolbar.addWidget(self.search, stretch=1)

        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Name", "Cache Size", "Cleanup Score", "Version"])
        self.sort_combo.currentTextChanged.connect(self._filter_apps)
        toolbar.addWidget(self.sort_combo)

        self.view_combo = QComboBox()
        self.view_combo.addItems(["Grid View", "List View"])
        self.view_combo.currentTextChanged.connect(self._switch_view)
        toolbar.addWidget(self.view_combo)

        self.btn_scan = ActionButton("Scan Apps", "primary")
        self.btn_scan.clicked.connect(self._scan_apps)
        toolbar.addWidget(self.btn_scan)

        self.btn_bulk_clean = ActionButton("Bulk Clean", "secondary")
        self.btn_bulk_clean.clicked.connect(self._bulk_clean)
        toolbar.addWidget(self.btn_bulk_clean)
        layout.addLayout(toolbar)

        self.progress = ProgressCard("Scanning...")
        self.progress.hide()
        layout.addWidget(self.progress)

        # Stacked views
        self.stack = QStackedWidget()

        # Grid view
        grid_scroll = QScrollArea()
        grid_scroll.setWidgetResizable(True)
        grid_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(12)
        grid_scroll.setWidget(self.grid_container)
        self.stack.addWidget(grid_scroll)

        # List view
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Name", "Version", "Publisher", "Install Location",
            "Cache Size", "Status", "Score"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._on_table_double_click)
        self.stack.addWidget(self.table)

        layout.addWidget(self.stack, stretch=1)

        self.status_label = QLabel("Click 'Scan Apps' to detect installed applications")
        layout.addWidget(self.status_label)

    def _scan_apps(self):
        detector = self.services.get("detector")
        if not detector or not self.worker:
            return
        self.btn_scan.setEnabled(False)
        self.progress.show()
        self.progress.set_progress(0, "Starting scan...")
        detector.set_progress_callback(lambda c, t, m: self.progress.set_progress(int(c / max(t, 1) * 100), m))
        self.worker.run(detector.scan_all, on_finished=self._on_scan_done, on_error=self._on_scan_error)

    def _on_scan_done(self, apps):
        self._apps = apps or []
        self._filter_apps()
        self.btn_scan.setEnabled(True)
        self.progress.hide()
        self.status_label.setText(f"Found {len(self._apps)} applications")

    def _on_scan_error(self, error):
        self.btn_scan.setEnabled(True)
        self.progress.hide()
        self.status_label.setText(f"Scan error: {error[:200]}")

    def _filter_apps(self):
        query = self.search.text().lower()
        self._filtered = [a for a in self._apps if query in a.get("name", "").lower()]

        sort_by = self.sort_combo.currentText()
        if sort_by == "Cache Size":
            self._filtered.sort(key=lambda a: a.get("cache_size", 0), reverse=True)
        elif sort_by == "Cleanup Score":
            self._filtered.sort(key=lambda a: a.get("cleanup_score", 0), reverse=True)
        elif sort_by == "Version":
            self._filtered.sort(key=lambda a: a.get("version", ""))
        else:
            self._filtered.sort(key=lambda a: a.get("name", "").lower())

        self._populate_grid()
        self._populate_table()

    def _populate_grid(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cols = 3
        for i, app in enumerate(self._filtered):
            card = AppCard(app)
            card.clicked.connect(self.app_selected.emit)
            card.clean_requested.connect(self._clean_app)
            self.grid_layout.addWidget(card, i // cols, i % cols)

    def _populate_table(self):
        self.table.setRowCount(len(self._filtered))
        for row, app in enumerate(self._filtered):
            self.table.setItem(row, 0, QTableWidgetItem(app.get("name", "")))
            self.table.setItem(row, 1, QTableWidgetItem(app.get("version", "")))
            self.table.setItem(row, 2, QTableWidgetItem(app.get("publisher", "")))
            self.table.setItem(row, 3, QTableWidgetItem(app.get("install_location", "")))
            self.table.setItem(row, 4, QTableWidgetItem(app.get("cache_size_formatted", "")))
            status = "Running" if app.get("is_running") else "Stopped"
            self.table.setItem(row, 5, QTableWidgetItem(status))
            self.table.setItem(row, 6, QTableWidgetItem(str(app.get("cleanup_score", 0))))
            self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, app)

    def _switch_view(self, view):
        self.stack.setCurrentIndex(0 if view == "Grid View" else 1)

    def _on_table_double_click(self, index):
        row = index.row()
        item = self.table.item(row, 0)
        if item:
            app = item.data(Qt.ItemDataRole.UserRole)
            if app:
                self.app_selected.emit(app)

    def _clean_app(self, app):
        engine = self.services.get("cleaning")
        safety = self.services.get("safety")
        if not engine:
            return

        if safety:
            valid, msg = safety.validate_app_operation(app.get("name", ""), "clean")
            if not valid:
                QMessageBox.warning(self, "Blocked", msg)
                return

        reply = QMessageBox.question(
            self, "Confirm Clean",
            f"Clean cache and temp files for {app.get('name', '')}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes and self.worker:
            self.worker.run(
                engine.clean_app, app,
                on_finished=lambda r: self.status_label.setText(
                    f"Cleaned {app.get('name')}: freed {r.get('total_freed_formatted', '0 B')}"
                ),
            )

    def _bulk_clean(self):
        selected = self._filtered[:10]
        if not selected:
            return
        reply = QMessageBox.question(
            self, "Bulk Clean",
            f"Clean top {len(selected)} apps by cache size?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        engine = self.services.get("cleaning")
        if engine and self.worker:
            def bulk_clean():
                total = 0
                for app in selected:
                    result = engine.clean_app(app)
                    total += result.get("total_freed", 0)
                from utils.file_utils import format_size
                return format_size(total)

            self.worker.run(bulk_clean, on_finished=lambda r: self.status_label.setText(f"Bulk clean freed: {r}"))
