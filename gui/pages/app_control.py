"""Per-app control center."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox,
    QGroupBox, QScrollArea, QFrame, QMessageBox, QFileDialog,
    QLineEdit, QTabWidget, QListWidget, QPushButton,
)
from PyQt6.QtCore import Qt

from widgets.common import ActionButton, SectionHeader, ProgressCard


class AppControlPage(QWidget):
    """Detailed control center for a single application."""

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self.current_app = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        self.header = SectionHeader("App Control Center", "Select an app from the Applications panel")
        layout.addWidget(self.header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self.content_layout = QVBoxLayout(container)
        self.content_layout.setSpacing(16)

        # App info
        self.info_frame = QFrame()
        self.info_frame.setProperty("class", "card")
        info_layout = QVBoxLayout(self.info_frame)
        self.app_name_label = QLabel("No app selected")
        self.app_name_label.setStyleSheet("font-size: 18pt; font-weight: bold;")
        info_layout.addWidget(self.app_name_label)
        self.app_details = QLabel("")
        self.app_details.setWordWrap(True)
        info_layout.addWidget(self.app_details)
        self.content_layout.addWidget(self.info_frame)

        # Actions tabs
        tabs = QTabWidget()

        # Cleanup tab
        cleanup_tab = QWidget()
        cleanup_layout = QVBoxLayout(cleanup_tab)
        self.chk_cache = QCheckBox("Clear cache")
        self.chk_cache.setChecked(True)
        self.chk_temp = QCheckBox("Clear temp files")
        self.chk_temp.setChecked(True)
        self.chk_logs = QCheckBox("Delete logs")
        self.chk_logs.setChecked(True)
        self.chk_all_data = QCheckBox("Delete all app data (destructive)")
        self.chk_kill = QCheckBox("Kill running processes")
        self.chk_kill.setChecked(True)
        for chk in [self.chk_cache, self.chk_temp, self.chk_logs, self.chk_all_data, self.chk_kill]:
            cleanup_layout.addWidget(chk)

        btn_row = QHBoxLayout()
        self.btn_clean = ActionButton("Run Cleanup", "primary")
        self.btn_clean.clicked.connect(self._run_cleanup)
        btn_row.addWidget(self.btn_clean)
        cleanup_layout.addLayout(btn_row)
        cleanup_layout.addStretch()
        tabs.addTab(cleanup_tab, "Cleanup")

        # Folders tab
        folders_tab = QWidget()
        folders_layout = QVBoxLayout(folders_tab)
        self.folders_list = QListWidget()
        folders_layout.addWidget(self.folders_list)

        folder_btns = QHBoxLayout()
        btn_add_folder = ActionButton("Add Folder", "secondary")
        btn_add_folder.clicked.connect(self._add_folder)
        btn_exclude = ActionButton("Add Exclusion", "secondary")
        btn_exclude.clicked.connect(self._add_exclusion)
        folder_btns.addWidget(btn_add_folder)
        folder_btns.addWidget(btn_exclude)
        folder_btns.addStretch()
        folders_layout.addLayout(folder_btns)
        tabs.addTab(folders_tab, "Folders")

        # Uninstall tab
        uninstall_tab = QWidget()
        uninstall_layout = QVBoxLayout(uninstall_tab)
        self.reinstall_path = QLineEdit()
        self.reinstall_path.setPlaceholderText("Path to installer (EXE/MSI) for reinstall...")
        uninstall_layout.addWidget(self.reinstall_path)

        btn_browse = ActionButton("Browse Installer", "secondary")
        btn_browse.clicked.connect(self._browse_installer)
        uninstall_layout.addWidget(btn_browse)

        uninstall_btns = QHBoxLayout()
        self.btn_uninstall = ActionButton("Uninstall", "danger")
        self.btn_uninstall.clicked.connect(self._uninstall_app)
        self.btn_reinstall = ActionButton("Reinstall", "primary")
        self.btn_reinstall.clicked.connect(self._reinstall_app)
        uninstall_btns.addWidget(self.btn_uninstall)
        uninstall_btns.addWidget(self.btn_reinstall)
        uninstall_layout.addLayout(uninstall_btns)

        self.btn_backup = ActionButton("Backup App Data", "secondary")
        self.btn_backup.clicked.connect(self._backup_app)
        uninstall_layout.addWidget(self.btn_backup)
        uninstall_layout.addStretch()
        tabs.addTab(uninstall_tab, "Uninstall/Reinstall")

        # Custom rules tab
        rules_tab = QWidget()
        rules_layout = QVBoxLayout(rules_tab)
        self.custom_script_path = QLineEdit()
        self.custom_script_path.setPlaceholderText("Path to custom cleanup script...")
        rules_layout.addWidget(self.custom_script_path)
        btn_script = ActionButton("Browse Script", "secondary")
        btn_script.clicked.connect(self._browse_script)
        rules_layout.addWidget(btn_script)
        self.chk_ram_opt = QCheckBox("Enable RAM optimization for this app")
        self.chk_ram_opt.setChecked(True)
        rules_layout.addWidget(self.chk_ram_opt)
        btn_save_rules = ActionButton("Save Rules", "primary")
        btn_save_rules.clicked.connect(self._save_rules)
        rules_layout.addWidget(btn_save_rules)
        rules_layout.addStretch()
        tabs.addTab(rules_tab, "Custom Rules")

        self.content_layout.addWidget(tabs)

        self.progress = ProgressCard("Operation in progress...")
        self.progress.hide()
        self.content_layout.addWidget(self.progress)

        scroll.setWidget(container)
        layout.addWidget(scroll, stretch=1)

        self._set_enabled(False)

    def load_app(self, app: dict):
        self.current_app = app
        name = app.get("name", "Unknown")
        self.header.title.setText(f"Control Center: {name}")
        self.app_name_label.setText(name)
        details = (
            f"Version: {app.get('version', '?')} | Publisher: {app.get('publisher', '?')}\n"
            f"Location: {app.get('install_location', 'N/A')}\n"
            f"Cache: {app.get('cache_size_formatted', '0 B')} | Score: {app.get('cleanup_score', 0)} | "
            f"Status: {'Running' if app.get('is_running') else 'Stopped'}"
        )
        self.app_details.setText(details)

        self.folders_list.clear()
        for folder in app.get("associated_folders", []) + app.get("data_folders", []):
            self.folders_list.addItem(folder)

        config = self.services.get("config")
        if config:
            app_cfg = config.get_app_config(name)
            self.reinstall_path.setText(app_cfg.get("reinstall_source", ""))
            self.custom_script_path.setText(
                app_cfg.get("custom_scripts", [""])[0] if app_cfg.get("custom_scripts") else ""
            )
            self.chk_ram_opt.setChecked(app_cfg.get("ram_optimization", True))

        self._set_enabled(True)

    def _set_enabled(self, enabled: bool):
        for btn in [self.btn_clean, self.btn_uninstall, self.btn_reinstall, self.btn_backup]:
            btn.setEnabled(enabled)

    def _get_actions(self) -> dict:
        return {
            "clear_cache": self.chk_cache.isChecked(),
            "clear_temp": self.chk_temp.isChecked(),
            "delete_logs": self.chk_logs.isChecked(),
            "delete_all_data": self.chk_all_data.isChecked(),
            "kill_process": self.chk_kill.isChecked(),
        }

    def _run_cleanup(self):
        if not self.current_app:
            return
        engine = self.services.get("cleaning")
        if engine and self.worker:
            self.progress.show()
            actions = self._get_actions()
            self.worker.run(
                engine.clean_app, self.current_app, actions,
                on_finished=self._on_cleanup_done,
            )

    def _on_cleanup_done(self, result):
        self.progress.hide()
        freed = result.get("total_freed_formatted", "0 B")
        QMessageBox.information(self, "Cleanup Complete", f"Freed: {freed}")

    def _uninstall_app(self):
        if not self.current_app:
            return
        reply = QMessageBox.warning(
            self, "Confirm Uninstall",
            f"Uninstall {self.current_app.get('name')}? This will remove the application and clean residuals.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        uninstaller = self.services.get("uninstaller")
        if uninstaller and self.worker:
            self.progress.show()
            self.worker.run(
                uninstaller.uninstall, self.current_app,
                on_finished=lambda r: self._on_uninstall_done(r),
            )

    def _on_uninstall_done(self, result):
        self.progress.hide()
        QMessageBox.information(self, "Uninstall", f"Status: {result.get('status', 'unknown')}")

    def _reinstall_app(self):
        if not self.current_app:
            return
        uninstaller = self.services.get("uninstaller")
        if uninstaller and self.worker:
            path = self.reinstall_path.text()
            self.progress.show()
            self.worker.run(
                uninstaller.reinstall, self.current_app, path,
                on_finished=lambda r: self._on_uninstall_done(r),
            )

    def _backup_app(self):
        if not self.current_app:
            return
        backup_mgr = self.services.get("backup")
        if backup_mgr:
            folders = self.current_app.get("associated_folders", []) + self.current_app.get("data_folders", [])
            success, path = backup_mgr.backup_app(self.current_app.get("name", ""), folders)
            if success:
                QMessageBox.information(self, "Backup", f"Backup saved to:\n{path}")
            else:
                QMessageBox.warning(self, "Backup Failed", path)

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder to Clean")
        if folder and self.current_app:
            config = self.services.get("config")
            if config:
                app_cfg = config.get_app_config(self.current_app["name"])
                app_cfg["folders_to_clean"].append(folder)
                config.save()
                self.folders_list.addItem(f"[Clean] {folder}")

    def _add_exclusion(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder to Exclude")
        if folder and self.current_app:
            config = self.services.get("config")
            if config:
                app_cfg = config.get_app_config(self.current_app["name"])
                app_cfg["exclude_folders"].append(folder)
                config.save()
                self.folders_list.addItem(f"[Exclude] {folder}")

    def _browse_installer(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Installer", "",
            "Installers (*.exe *.msi);;All Files (*.*)"
        )
        if path:
            self.reinstall_path.setText(path)

    def _browse_script(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Script", "",
            "Scripts (*.py *.ps1 *.bat);;All Files (*.*)"
        )
        if path:
            self.custom_script_path.setText(path)

    def _save_rules(self):
        if not self.current_app:
            return
        config = self.services.get("config")
        if config:
            app_cfg = config.get_app_config(self.current_app["name"])
            app_cfg["reinstall_source"] = self.reinstall_path.text()
            script = self.custom_script_path.text()
            app_cfg["custom_scripts"] = [script] if script else []
            app_cfg["ram_optimization"] = self.chk_ram_opt.isChecked()
            config.save()
            QMessageBox.information(self, "Saved", "Custom rules saved successfully.")
