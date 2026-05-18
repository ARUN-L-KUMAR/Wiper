"""Logs and reporting page."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QLabel, QFileDialog, QMessageBox,
)
from PyQt6.QtCore import Qt

from widgets.common import ActionButton, SectionHeader, StatCard
from utils.file_utils import format_size


class LogsPage(QWidget):
    """View cleanup logs, errors, and automation history."""

    def __init__(self, services: dict, parent=None):
        super().__init__(parent)
        self.services = services
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        layout.addWidget(SectionHeader("Logs & Reports", "Cleanup history, errors, and analytics"))

        # Analytics cards
        analytics_row = QHBoxLayout()
        self.total_cleaned = StatCard("Total Cleaned", "0 B")
        self.total_actions = StatCard("Total Actions", "0")
        self.total_automations = StatCard("Automations", "0")
        self.total_errors = StatCard("Errors", "0")
        analytics_row.addWidget(self.total_cleaned)
        analytics_row.addWidget(self.total_actions)
        analytics_row.addWidget(self.total_automations)
        analytics_row.addWidget(self.total_errors)
        layout.addLayout(analytics_row)

        tabs = QTabWidget()

        self.cleanup_table = self._create_table(
            ["Timestamp", "Action", "Target", "Size", "Status"]
        )
        tabs.addTab(self.cleanup_table, "Cleanup Logs")

        self.error_table = self._create_table(
            ["Timestamp", "Source", "Message"]
        )
        tabs.addTab(self.error_table, "Error Logs")

        self.auto_table = self._create_table(
            ["Timestamp", "Profile", "Status", "Actions", "Freed"]
        )
        tabs.addTab(self.auto_table, "Automation History")

        layout.addWidget(tabs, stretch=1)

        btn_row = QHBoxLayout()
        btn_refresh = ActionButton("Refresh", "secondary")
        btn_refresh.clicked.connect(self.refresh)
        btn_csv = ActionButton("Export CSV", "secondary")
        btn_csv.clicked.connect(self._export_csv)
        btn_json = ActionButton("Export JSON Report", "primary")
        btn_json.clicked.connect(self._export_json)
        btn_row.addWidget(btn_refresh)
        btn_row.addWidget(btn_csv)
        btn_row.addWidget(btn_json)
        btn_row.addStretch()
        layout.addLayout(btn_row)

    def _create_table(self, headers: list) -> QTableWidget:
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setAlternatingRowColors(True)
        return table

    def refresh(self):
        db = self.services.get("db")
        if not db:
            return

        analytics = db.get_analytics()
        self.total_cleaned.set_value(format_size(analytics.get("total_cleaned_bytes", 0)))
        self.total_actions.set_value(str(analytics.get("total_actions", 0)))
        self.total_automations.set_value(str(analytics.get("total_automations", 0)))
        self.total_errors.set_value(str(analytics.get("total_errors", 0)))

        cleanup_logs = db.get_cleanup_logs(200)
        self.cleanup_table.setRowCount(len(cleanup_logs))
        for row, log in enumerate(cleanup_logs):
            self.cleanup_table.setItem(row, 0, QTableWidgetItem(log.get("timestamp", "")[:19]))
            self.cleanup_table.setItem(row, 1, QTableWidgetItem(log.get("action", "")))
            self.cleanup_table.setItem(row, 2, QTableWidgetItem(log.get("target", "")))
            self.cleanup_table.setItem(row, 3, QTableWidgetItem(format_size(log.get("size_bytes", 0))))
            self.cleanup_table.setItem(row, 4, QTableWidgetItem(log.get("status", "")))

        error_logs = db.get_error_logs(100)
        self.error_table.setRowCount(len(error_logs))
        for row, log in enumerate(error_logs):
            self.error_table.setItem(row, 0, QTableWidgetItem(log.get("timestamp", "")[:19]))
            self.error_table.setItem(row, 1, QTableWidgetItem(log.get("source", "")))
            self.error_table.setItem(row, 2, QTableWidgetItem(log.get("message", "")[:200]))

        auto_logs = db.get_automation_history(100)
        self.auto_table.setRowCount(len(auto_logs))
        for row, log in enumerate(auto_logs):
            self.auto_table.setItem(row, 0, QTableWidgetItem(log.get("timestamp", "")[:19]))
            self.auto_table.setItem(row, 1, QTableWidgetItem(log.get("profile_name", "")))
            self.auto_table.setItem(row, 2, QTableWidgetItem(log.get("status", "")))
            self.auto_table.setItem(row, 3, QTableWidgetItem(str(log.get("actions_run", 0))))
            self.auto_table.setItem(row, 4, QTableWidgetItem(format_size(log.get("size_freed", 0))))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "cleanup_report.csv", "CSV (*.csv)")
        if path:
            db = self.services.get("db")
            if db:
                db.export_report_csv(path)
                QMessageBox.information(self, "Exported", f"Report saved to {path}")

    def _export_json(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", "cleanup_report.json", "JSON (*.json)")
        if path:
            db = self.services.get("db")
            if db:
                db.export_report_json(path)
                QMessageBox.information(self, "Exported", f"Report saved to {path}")

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
