"""Reusable UI widgets."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QProgressBar, QLineEdit,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont


class StatCard(QFrame):
    """Dashboard stat card widget."""

    def __init__(self, title: str, value: str = "0", icon: str = "", parent=None):
        super().__init__(parent)
        self.setProperty("class", "stat-card")
        self.setObjectName("statCard")
        self.setMinimumSize(180, 100)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        header = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setProperty("class", "stat-label")
        header.addWidget(self.title_label)
        if icon:
            icon_label = QLabel(icon)
            icon_label.setStyleSheet("font-size: 16pt;")
            header.addWidget(icon_label)
        header.addStretch()
        layout.addLayout(header)

        self.value_label = QLabel(value)
        self.value_label.setProperty("class", "stat-value")
        self.value_label.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        layout.addWidget(self.value_label)

        self.sub_label = QLabel("")
        self.sub_label.setProperty("class", "stat-label")
        layout.addWidget(self.sub_label)

    def set_value(self, value: str, sub: str = "") -> None:
        if self.value_label.text() != value:
            self.value_label.setText(value)
        if sub and self.sub_label.text() != sub:
            self.sub_label.setText(sub)
        elif not sub and self.sub_label.text():
            self.sub_label.clear()


class ProgressCard(QFrame):
    """Card with title, progress bar, and status."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)

        self.title_label = QLabel(title)
        layout.addWidget(self.title_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(True)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setProperty("class", "stat-label")
        layout.addWidget(self.status_label)

    def set_progress(self, value: int, status: str = "") -> None:
        self.progress.setValue(value)
        if status:
            self.status_label.setText(status)


class SearchBar(QLineEdit):
    """Styled search input with signal."""

    search_changed = pyqtSignal(str)

    def __init__(self, placeholder: str = "Search...", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setClearButtonEnabled(True)
        self.setMinimumHeight(36)
        self.textChanged.connect(self.search_changed.emit)


class ActionButton(QPushButton):
    """Styled action button."""

    def __init__(self, text: str, style: str = "primary", parent=None):
        super().__init__(text, parent)
        self.setProperty("class", style)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(36)


class AppCard(QFrame):
    """Application card for grid view."""

    clicked = pyqtSignal(dict)
    clean_requested = pyqtSignal(dict)

    def __init__(self, app_data: dict, parent=None):
        super().__init__(parent)
        self.app_data = app_data
        self.setProperty("class", "card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(280, 140)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)

        header = QHBoxLayout()
        name = app_data.get("name", "Unknown")
        self.name_label = QLabel(name)
        self.name_label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.name_label.setWordWrap(True)
        header.addWidget(self.name_label, stretch=1)

        status = "Running" if app_data.get("is_running") else "Stopped"
        self.status_label = QLabel(status)
        self.status_label.setProperty("class", "stat-label")
        header.addWidget(self.status_label)
        layout.addLayout(header)

        info = QHBoxLayout()
        self.version_label = QLabel(f"v{app_data.get('version', '?')}")
        self.version_label.setProperty("class", "stat-label")
        info.addWidget(self.version_label)
        info.addStretch()
        self.size_label = QLabel(app_data.get("cache_size_formatted", "0 B"))
        self.size_label.setProperty("class", "stat-label")
        info.addWidget(self.size_label)
        layout.addLayout(info)

        footer = QHBoxLayout()
        score = app_data.get("cleanup_score", 0)
        self.score_label = QLabel(f"Score: {score}")
        self.score_label.setProperty("class", "stat-label")
        footer.addWidget(self.score_label)
        footer.addStretch()

        clean_btn = ActionButton("Clean", "secondary")
        clean_btn.setMaximumWidth(80)
        clean_btn.clicked.connect(lambda: self.clean_requested.emit(self.app_data))
        footer.addWidget(clean_btn)
        layout.addLayout(footer)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.app_data)
        super().mousePressEvent(event)


class SidebarButton(QPushButton):
    """Sidebar navigation button."""

    def __init__(self, text: str, icon: str = "", parent=None):
        label = f"  {icon}  {text}" if icon else f"  {text}"
        super().__init__(label, parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class SectionHeader(QWidget):
    """Section header with title and optional action."""

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 8)
        layout.setSpacing(2)

        self.title = QLabel(title)
        self.title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(self.title)

        if subtitle:
            self.subtitle = QLabel(subtitle)
            self.subtitle.setProperty("class", "stat-label")
            layout.addWidget(self.subtitle)
