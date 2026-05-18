"""Settings and theme customization page."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QComboBox,
    QSpinBox, QSlider, QScrollArea, QFrame, QLabel, QLineEdit,
    QFileDialog, QMessageBox, QCheckBox, QTabWidget,
)
from PyQt6.QtCore import Qt

from widgets.common import ActionButton, SectionHeader


class SettingsPage(QWidget):
    """Application settings and UI customization."""

    theme_changed = None  # set by main window

    def __init__(self, services: dict, parent=None):
        super().__init__(parent)
        self.services = services
        self._setup_ui()
        self._load_settings()

    def _setup_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        layout.addWidget(SectionHeader("Settings", "Customize appearance, safety, and behavior"))

        tabs = QTabWidget()

        # Appearance tab
        appearance = QWidget()
        app_layout = QVBoxLayout(appearance)

        theme_group = QGroupBox("Theme")
        theme_layout = QVBoxLayout(theme_group)

        row = QHBoxLayout()
        row.addWidget(QLabel("Theme Mode:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        row.addWidget(self.theme_combo)
        theme_layout.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Accent Color:"))
        self.accent_input = QLineEdit("#3B82F6")
        row2.addWidget(self.accent_input)
        theme_layout.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("Font Family:"))
        self.font_combo = QComboBox()
        self.font_combo.addItems(["Segoe UI", "Consolas", "Arial", "Calibri", "Tahoma"])
        self.font_combo.setEditable(True)
        row3.addWidget(self.font_combo)

        row3.addWidget(QLabel("Font Size:"))
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 18)
        self.font_size.setValue(10)
        row3.addWidget(self.font_size)
        theme_layout.addLayout(row3)

        row4 = QHBoxLayout()
        row4.addWidget(QLabel("Window Transparency:"))
        self.transparency = QSlider(Qt.Orientation.Horizontal)
        self.transparency.setRange(70, 100)
        self.transparency.setValue(100)
        row4.addWidget(self.transparency)
        theme_layout.addLayout(row4)

        self.chk_animations = QCheckBox("Enable animations")
        self.chk_animations.setChecked(True)
        theme_layout.addWidget(self.chk_animations)

        theme_btns = QHBoxLayout()
        btn_apply = ActionButton("Apply Theme", "primary")
        btn_apply.clicked.connect(self._apply_theme)
        btn_export_theme = ActionButton("Export Theme", "secondary")
        btn_export_theme.clicked.connect(self._export_theme)
        btn_import_theme = ActionButton("Import Theme", "secondary")
        btn_import_theme.clicked.connect(self._import_theme)
        theme_btns.addWidget(btn_apply)
        theme_btns.addWidget(btn_export_theme)
        theme_btns.addWidget(btn_import_theme)
        theme_layout.addLayout(theme_btns)
        app_layout.addWidget(theme_group)

        view_group = QGroupBox("Layout")
        view_layout = QHBoxLayout(view_group)
        view_layout.addWidget(QLabel("Default View:"))
        self.view_combo = QComboBox()
        self.view_combo.addItems(["grid", "list"])
        view_layout.addWidget(self.view_combo)
        app_layout.addWidget(view_group)
        app_layout.addStretch()
        tabs.addTab(appearance, "Appearance")

        # Safety tab
        safety_tab = QWidget()
        safety_layout = QVBoxLayout(safety_tab)
        self.chk_safe_delete = QCheckBox("Safe delete mode (use Recycle Bin)")
        self.chk_safe_delete.setChecked(True)
        self.chk_restore = QCheckBox("Create restore point before cleanup")
        self.chk_restore.setChecked(True)
        self.chk_backup = QCheckBox("Backup before deletion")
        self.chk_backup.setChecked(True)
        self.chk_confirm = QCheckBox("Require confirmation for destructive actions")
        self.chk_confirm.setChecked(True)
        for chk in [self.chk_safe_delete, self.chk_restore, self.chk_backup, self.chk_confirm]:
            safety_layout.addWidget(chk)

        safety_info = QLabel("")
        safety_layout.addWidget(safety_info)
        self._safety_info = safety_info
        safety_layout.addStretch()
        tabs.addTab(safety_tab, "Safety")

        # Automation tab
        auto_tab = QWidget()
        auto_layout = QVBoxLayout(auto_tab)
        self.chk_startup = QCheckBox("Run cleanup on startup")
        self.chk_watchdog = QCheckBox("Enable watchdog mode")
        auto_layout.addWidget(self.chk_startup)
        auto_layout.addWidget(self.chk_watchdog)
        row = QHBoxLayout()
        row.addWidget(QLabel("Junk threshold (GB):"))
        self.junk_threshold = QSpinBox()
        self.junk_threshold.setRange(1, 100)
        self.junk_threshold.setValue(5)
        row.addWidget(self.junk_threshold)
        auto_layout.addLayout(row)
        auto_layout.addStretch()
        tabs.addTab(auto_tab, "Automation")

        # Config tab
        config_tab = QWidget()
        config_layout = QVBoxLayout(config_tab)
        config_btns = QHBoxLayout()
        btn_export = ActionButton("Export Config", "secondary")
        btn_export.clicked.connect(self._export_config)
        btn_import = ActionButton("Import Config", "secondary")
        btn_import.clicked.connect(self._import_config)
        btn_reset = ActionButton("Reset to Defaults", "danger")
        btn_reset.clicked.connect(self._reset_config)
        config_btns.addWidget(btn_export)
        config_btns.addWidget(btn_import)
        config_btns.addWidget(btn_reset)
        config_layout.addLayout(config_btns)
        config_layout.addStretch()
        tabs.addTab(config_tab, "Config")

        layout.addWidget(tabs)

        save_row = QHBoxLayout()
        btn_save = ActionButton("Save All Settings", "primary")
        btn_save.clicked.connect(self._save_settings)
        save_row.addWidget(btn_save)
        save_row.addStretch()
        layout.addLayout(save_row)

        scroll.setWidget(container)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _load_settings(self):
        config = self.services.get("config")
        if not config:
            return
        self.theme_combo.setCurrentText(config.get("ui.theme", "dark"))
        self.accent_input.setText(config.get("ui.accent_color", "#3B82F6"))
        self.font_combo.setCurrentText(config.get("ui.font_family", "Segoe UI"))
        self.font_size.setValue(config.get("ui.font_size", 10))
        self.transparency.setValue(int(config.get("ui.window_transparency", 1.0) * 100))
        self.chk_animations.setChecked(config.get("ui.animations_enabled", True))
        self.view_combo.setCurrentText(config.get("ui.view_mode", "grid"))
        self.chk_safe_delete.setChecked(config.get("safety.safe_delete_mode", True))
        self.chk_restore.setChecked(config.get("safety.create_restore_point", True))
        self.chk_backup.setChecked(config.get("safety.backup_before_delete", True))
        self.chk_confirm.setChecked(config.get("safety.require_confirmation", True))
        self.chk_startup.setChecked(config.get("automation.startup_cleanup", False))
        self.chk_watchdog.setChecked(config.get("automation.watchdog_mode", False))
        self.junk_threshold.setValue(int(config.get("automation.junk_threshold_gb", 5)))

        safety = self.services.get("safety")
        if safety:
            report = safety.get_safety_report()
            self._safety_info.setText(
                f"Admin: {'Yes' if report['is_admin'] else 'No'} | "
                f"Protected apps: {report['protected_apps_count']} | "
                f"Protected folders: {report['protected_folders_count']}"
            )

    def _save_settings(self):
        config = self.services.get("config")
        if not config:
            return
        config.set("ui.theme", self.theme_combo.currentText(), save=False)
        config.set("ui.accent_color", self.accent_input.text(), save=False)
        config.set("ui.font_family", self.font_combo.currentText(), save=False)
        config.set("ui.font_size", self.font_size.value(), save=False)
        config.set("ui.window_transparency", self.transparency.value() / 100, save=False)
        config.set("ui.animations_enabled", self.chk_animations.isChecked(), save=False)
        config.set("ui.view_mode", self.view_combo.currentText(), save=False)
        config.set("safety.safe_delete_mode", self.chk_safe_delete.isChecked(), save=False)
        config.set("safety.create_restore_point", self.chk_restore.isChecked(), save=False)
        config.set("safety.backup_before_delete", self.chk_backup.isChecked(), save=False)
        config.set("safety.require_confirmation", self.chk_confirm.isChecked(), save=False)
        config.set("automation.startup_cleanup", self.chk_startup.isChecked(), save=False)
        config.set("automation.watchdog_mode", self.chk_watchdog.isChecked(), save=False)
        config.set("automation.junk_threshold_gb", self.junk_threshold.value(), save=True)
        QMessageBox.information(self, "Saved", "Settings saved successfully.")

    def _apply_theme(self):
        config = self.services.get("config")
        if config:
            config.set("ui.theme", self.theme_combo.currentText(), save=False)
            config.set("ui.accent_color", self.accent_input.text(), save=True)
        if self.theme_changed:
            self.theme_changed()

    def _export_theme(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Theme", "", "JSON (*.json)")
        if path:
            config = self.services.get("config")
            if config:
                config.export_theme(path)
                QMessageBox.information(self, "Exported", f"Theme exported to {path}")

    def _import_theme(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Theme", "", "JSON (*.json)")
        if path:
            config = self.services.get("config")
            if config:
                config.import_theme(path)
                self._load_settings()
                if self.theme_changed:
                    self.theme_changed()
                QMessageBox.information(self, "Imported", "Theme imported successfully.")

    def _export_config(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Config", "", "JSON (*.json)")
        if path:
            config = self.services.get("config")
            if config:
                config.export_config(path)

    def _import_config(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Config", "", "JSON (*.json)")
        if path:
            config = self.services.get("config")
            if config:
                config.import_config(path)
                self._load_settings()

    def _reset_config(self):
        reply = QMessageBox.question(
            self, "Reset", "Reset all settings to defaults?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            config = self.services.get("config")
            if config:
                from copy import deepcopy
                config._config = deepcopy(config.DEFAULT_CONFIG)
                config.save()
                self._load_settings()
