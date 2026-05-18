"""Automation profiles and workflow builder."""

import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QGroupBox, QCheckBox, QLineEdit, QTextEdit, QScrollArea,
    QFrame, QMessageBox, QFileDialog, QLabel, QComboBox,
)
from PyQt6.QtCore import Qt

from widgets.common import ActionButton, SectionHeader, ProgressCard


class AutomationPage(QWidget):
    """Automation profile manager and workflow editor."""

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self._setup_ui()
        self._load_profiles()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Left: profile list
        left = QVBoxLayout()
        left.addWidget(SectionHeader("Automation Profiles", "Create and manage cleanup workflows"))

        self.profile_list = QListWidget()
        self.profile_list.currentItemChanged.connect(self._on_profile_selected)
        left.addWidget(self.profile_list, stretch=1)

        list_btns = QHBoxLayout()
        self.btn_new = ActionButton("New", "secondary")
        self.btn_new.clicked.connect(self._new_profile)
        self.btn_delete = ActionButton("Delete", "danger")
        self.btn_delete.clicked.connect(self._delete_profile)
        self.btn_import = ActionButton("Import", "secondary")
        self.btn_import.clicked.connect(self._import_profile)
        self.btn_export = ActionButton("Export", "secondary")
        self.btn_export.clicked.connect(self._export_profile)
        list_btns.addWidget(self.btn_new)
        list_btns.addWidget(self.btn_delete)
        list_btns.addWidget(self.btn_import)
        list_btns.addWidget(self.btn_export)
        left.addLayout(list_btns)
        layout.addLayout(left, stretch=1)

        # Right: profile editor
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)

        editor = QWidget()
        editor_layout = QVBoxLayout(editor)
        editor_layout.setSpacing(12)

        editor_layout.addWidget(QLabel("Profile Name"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Gaming Cleanup")
        editor_layout.addWidget(self.name_input)

        editor_layout.addWidget(QLabel("Apps (comma-separated)"))
        self.apps_input = QLineEdit()
        self.apps_input.setPlaceholderText("Discord, Steam, Antigravity")
        editor_layout.addWidget(self.apps_input)

        actions_group = QGroupBox("Actions")
        actions_layout = QVBoxLayout(actions_group)
        self.action_checks = {}
        for key, label in [
            ("clear_cache", "Clear cache"), ("delete_logs", "Delete logs"),
            ("optimize_ram", "Optimize RAM"), ("browser_cleanup", "Browser cleanup"),
            ("system_cleanup", "System cleanup"),
        ]:
            chk = QCheckBox(label)
            self.action_checks[key] = chk
            actions_layout.addWidget(chk)
        editor_layout.addWidget(actions_group)

        rules_group = QGroupBox("Custom Rules")
        rules_layout = QVBoxLayout(rules_group)
        self.chk_skip_running = QCheckBox("Skip if app is running")
        self.chk_backup = QCheckBox("Backup before delete")
        self.chk_backup.setChecked(True)
        rules_layout.addWidget(self.chk_skip_running)
        rules_layout.addWidget(self.chk_backup)
        editor_layout.addWidget(rules_group)

        schedule_group = QGroupBox("Schedule")
        schedule_layout = QHBoxLayout(schedule_group)
        self.schedule_input = QLineEdit()
        self.schedule_input.setPlaceholderText("e.g., daily 03:00 or every 30 minutes")
        schedule_layout.addWidget(self.schedule_input)
        self.btn_schedule = ActionButton("Set Schedule", "secondary")
        self.btn_schedule.clicked.connect(self._set_schedule)
        schedule_layout.addWidget(self.btn_schedule)
        editor_layout.addWidget(schedule_group)

        # JSON editor
        editor_layout.addWidget(QLabel("JSON Preview"))
        self.json_preview = QTextEdit()
        self.json_preview.setMaximumHeight(150)
        self.json_preview.setReadOnly(True)
        editor_layout.addWidget(self.json_preview)

        self.progress = ProgressCard("Running profile...")
        self.progress.hide()
        editor_layout.addWidget(self.progress)

        btn_row = QHBoxLayout()
        self.btn_save = ActionButton("Save Profile", "primary")
        self.btn_save.clicked.connect(self._save_profile)
        self.btn_run = ActionButton("Run Profile", "primary")
        self.btn_run.clicked.connect(self._run_profile)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_run)
        editor_layout.addLayout(btn_row)

        editor_layout.addStretch()
        right_scroll.setWidget(editor)
        layout.addWidget(right_scroll, stretch=2)

    def _load_profiles(self):
        self.profile_list.clear()
        automation = self.services.get("automation")
        if automation:
            for profile in automation.list_profiles():
                self.profile_list.addItem(profile["name"])

    def _on_profile_selected(self, current, previous):
        if not current:
            return
        automation = self.services.get("automation")
        if not automation:
            return
        profile = automation.get_profile(current.text())
        if profile:
            self._load_profile_to_editor(profile)

    def _load_profile_to_editor(self, profile: dict):
        self.name_input.setText(profile.get("profile_name", ""))
        self.apps_input.setText(", ".join(profile.get("apps", [])))
        actions = profile.get("actions", {})
        for key, chk in self.action_checks.items():
            chk.setChecked(actions.get(key, False))
        rules = profile.get("custom_rules", {})
        self.chk_skip_running.setChecked(rules.get("skip_if_running", False))
        self.chk_backup.setChecked(rules.get("backup_before_delete", True))
        self.json_preview.setPlainText(json.dumps(profile, indent=2))

    def _build_profile(self) -> dict:
        return {
            "profile_name": self.name_input.text() or "Unnamed Profile",
            "apps": [a.strip() for a in self.apps_input.text().split(",") if a.strip()],
            "actions": {key: chk.isChecked() for key, chk in self.action_checks.items()},
            "custom_rules": {
                "skip_if_running": self.chk_skip_running.isChecked(),
                "backup_before_delete": self.chk_backup.isChecked(),
            },
            "delay_seconds": 0,
            "pre_actions": [],
            "post_actions": [],
        }

    def _save_profile(self):
        automation = self.services.get("automation")
        if automation:
            profile = self._build_profile()
            if automation.save_profile(profile):
                self._load_profiles()
                self.json_preview.setPlainText(json.dumps(profile, indent=2))
                QMessageBox.information(self, "Saved", "Profile saved successfully.")

    def _run_profile(self):
        automation = self.services.get("automation")
        name = self.name_input.text()
        if not name or not automation:
            return
        self.progress.show()
        automation.set_progress_callback(lambda p, m: self.progress.set_progress(p, m))
        if self.worker:
            self.worker.run(
                automation.run_profile, name,
                on_finished=self._on_run_done,
            )

    def _on_run_done(self, result):
        self.progress.hide()
        freed = result.get("total_freed", 0)
        from utils.file_utils import format_size
        QMessageBox.information(
            self, "Profile Complete",
            f"Status: {result.get('status')}\nFreed: {format_size(freed)}"
        )

    def _new_profile(self):
        self.name_input.clear()
        self.apps_input.clear()
        for chk in self.action_checks.values():
            chk.setChecked(False)
        self.json_preview.clear()

    def _delete_profile(self):
        item = self.profile_list.currentItem()
        if not item:
            return
        automation = self.services.get("automation")
        if automation and automation.delete_profile(item.text()):
            self._load_profiles()
            self._new_profile()

    def _import_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Profile", "", "JSON (*.json)")
        if path:
            automation = self.services.get("automation")
            if automation and automation.import_profile(path):
                self._load_profiles()
                QMessageBox.information(self, "Imported", "Profile imported successfully.")

    def _export_profile(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Profile", "", "JSON (*.json)")
        if path:
            automation = self.services.get("automation")
            name = self.name_input.text()
            if automation and automation.export_profile(name, path):
                QMessageBox.information(self, "Exported", f"Profile exported to {path}")

    def _set_schedule(self):
        automation = self.services.get("automation")
        name = self.name_input.text()
        schedule_str = self.schedule_input.text()
        if automation and name and schedule_str:
            if automation.schedule_profile(name, schedule_str):
                automation.start_scheduler()
                QMessageBox.information(self, "Scheduled", f"Profile '{name}' scheduled: {schedule_str}")
