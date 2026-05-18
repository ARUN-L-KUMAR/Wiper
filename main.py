#!/usr/bin/env python3
"""PC Optimizer Pro - Windows Desktop Automation Tool."""

import sys
import os

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from core.config_manager import ConfigManager
from core.event_system import EventBus
from database.db_manager import DatabaseManager
from gui.main_window import MainWindow


def main():
    # High DPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("PC Optimizer Pro")
    app.setOrganizationName("PCOptimizer")
    app.setApplicationVersion("1.0.0")

    # Initialize core systems
    config = ConfigManager()
    events = EventBus()
    db = DatabaseManager()

    # Default font from config
    font_family = config.get("ui.font_family", "Segoe UI")
    font_size = config.get("ui.font_size", 10)
    app.setFont(QFont(font_family, font_size))

    window = MainWindow(config, events, db)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
