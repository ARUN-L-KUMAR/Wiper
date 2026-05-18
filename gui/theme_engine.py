"""Theme engine with QSS generation and import/export."""

from pathlib import Path
from typing import Dict, Optional


class ThemeEngine:
    """Generates and applies QSS themes from configuration."""

    BASE_QSS = """
    * {{
        font-family: "{font_family}";
        font-size: {font_size}pt;
    }}

    QMainWindow, QDialog {{
        background-color: {background_color};
    }}

    QWidget {{
        color: {text_color};
        background-color: transparent;
    }}

    #sidebar {{
        background-color: {surface_color};
        border-right: 1px solid {border_color};
    }}

    #sidebar QPushButton {{
        background-color: transparent;
        color: {text_secondary};
        border: none;
        border-radius: 8px;
        padding: 12px 16px;
        text-align: left;
        font-size: {font_size}pt;
        min-height: 20px;
    }}

    #sidebar QPushButton:hover {{
        background-color: {hover_color};
        color: {text_color};
    }}

    #sidebar QPushButton:checked {{
        background-color: {accent_color};
        color: white;
        font-weight: bold;
    }}

    #header {{
        background-color: {surface_color};
        border-bottom: 1px solid {border_color};
        min-height: 56px;
    }}

    #header QLabel {{
        font-size: {title_size}pt;
        font-weight: bold;
        color: {text_color};
    }}

    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: {surface_color};
        width: 8px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical {{
        background: {border_color};
        border-radius: 4px;
        min-height: 30px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {accent_color};
    }}

    QScrollBar:horizontal {{
        background: {surface_color};
        height: 8px;
        border-radius: 4px;
    }}

    QScrollBar::handle:horizontal {{
        background: {border_color};
        border-radius: 4px;
    }}

    .card {{
        background-color: {surface_color};
        border: 1px solid {border_color};
        border-radius: 12px;
        padding: 16px;
    }}

    .stat-card {{
        background-color: {surface_color};
        border: 1px solid {border_color};
        border-radius: 12px;
        padding: 20px;
    }}

    .stat-value {{
        font-size: 24pt;
        font-weight: bold;
        color: {accent_color};
    }}

    .stat-label {{
        font-size: {font_size}pt;
        color: {text_secondary};
    }}

    QPushButton.primary {{
        background-color: {accent_color};
        color: white;
        border: none;
        border-radius: 8px;
        padding: 10px 20px;
        font-weight: bold;
    }}

    QPushButton.primary:hover {{
        background-color: {accent_hover};
    }}

    QPushButton.primary:pressed {{
        background-color: {accent_pressed};
    }}

    QPushButton.secondary {{
        background-color: {surface_color};
        color: {text_color};
        border: 1px solid {border_color};
        border-radius: 8px;
        padding: 10px 20px;
    }}

    QPushButton.secondary:hover {{
        border-color: {accent_color};
        color: {accent_color};
    }}

    QPushButton.danger {{
        background-color: {danger_color};
        color: white;
        border: none;
        border-radius: 8px;
        padding: 10px 20px;
        font-weight: bold;
    }}

    QPushButton.danger:hover {{
        background-color: #DC2626;
    }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {input_bg};
        color: {text_color};
        border: 1px solid {border_color};
        border-radius: 8px;
        padding: 8px 12px;
        min-height: 20px;
    }}

    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border-color: {accent_color};
    }}

    QComboBox::drop-down {{
        border: none;
        padding-right: 8px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {surface_color};
        color: {text_color};
        border: 1px solid {border_color};
        selection-background-color: {accent_color};
    }}

    QCheckBox {{
        spacing: 8px;
        color: {text_color};
    }}

    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 4px;
        border: 2px solid {border_color};
        background: {input_bg};
    }}

    QCheckBox::indicator:checked {{
        background: {accent_color};
        border-color: {accent_color};
    }}

    QProgressBar {{
        background-color: {input_bg};
        border: none;
        border-radius: 6px;
        height: 8px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: {accent_color};
        border-radius: 6px;
    }}

    QTableWidget {{
        background-color: {surface_color};
        alternate-background-color: {background_color};
        border: 1px solid {border_color};
        border-radius: 8px;
        gridline-color: {border_color};
    }}

    QTableWidget::item {{
        padding: 8px;
    }}

    QTableWidget::item:selected {{
        background-color: {accent_color};
        color: white;
    }}

    QHeaderView::section {{
        background-color: {background_color};
        color: {text_secondary};
        border: none;
        border-bottom: 1px solid {border_color};
        padding: 10px;
        font-weight: bold;
    }}

    QTabWidget::pane {{
        border: 1px solid {border_color};
        border-radius: 8px;
        background: {surface_color};
    }}

    QTabBar::tab {{
        background: {background_color};
        color: {text_secondary};
        border: 1px solid {border_color};
        border-bottom: none;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        padding: 10px 20px;
        margin-right: 2px;
    }}

    QTabBar::tab:selected {{
        background: {surface_color};
        color: {accent_color};
        font-weight: bold;
    }}

    QGroupBox {{
        border: 1px solid {border_color};
        border-radius: 8px;
        margin-top: 12px;
        padding-top: 16px;
        font-weight: bold;
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        padding: 0 8px;
        color: {text_color};
    }}

    QListWidget {{
        background-color: {surface_color};
        border: 1px solid {border_color};
        border-radius: 8px;
        padding: 4px;
    }}

    QListWidget::item {{
        padding: 8px;
        border-radius: 6px;
    }}

    QListWidget::item:selected {{
        background-color: {accent_color};
        color: white;
    }}

    QListWidget::item:hover {{
        background-color: {hover_color};
    }}

    QToolTip {{
        background-color: {surface_color};
        color: {text_color};
        border: 1px solid {border_color};
        border-radius: 4px;
        padding: 6px;
    }}

    QSlider::groove:horizontal {{
        background: {input_bg};
        height: 6px;
        border-radius: 3px;
    }}

    QSlider::handle:horizontal {{
        background: {accent_color};
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }}

    QTextEdit, QPlainTextEdit {{
        background-color: {input_bg};
        color: {text_color};
        border: 1px solid {border_color};
        border-radius: 8px;
        padding: 8px;
    }}
    """

    DARK_COLORS = {
        "background_color": "#0F172A",
        "surface_color": "#1E293B",
        "text_color": "#F1F5F9",
        "text_secondary": "#94A3B8",
        "accent_color": "#3B82F6",
        "accent_hover": "#2563EB",
        "accent_pressed": "#1D4ED8",
        "border_color": "#334155",
        "hover_color": "#334155",
        "input_bg": "#0F172A",
        "danger_color": "#EF4444",
    }

    LIGHT_COLORS = {
        "background_color": "#F8FAFC",
        "surface_color": "#FFFFFF",
        "text_color": "#0F172A",
        "text_secondary": "#64748B",
        "accent_color": "#3B82F6",
        "accent_hover": "#2563EB",
        "accent_pressed": "#1D4ED8",
        "border_color": "#E2E8F0",
        "hover_color": "#F1F5F9",
        "input_bg": "#FFFFFF",
        "danger_color": "#EF4444",
    }

    def __init__(self, config=None):
        self.config = config

    def generate_qss(self, theme: str = "dark", custom: Dict = None) -> str:
        colors = self.DARK_COLORS if theme == "dark" else self.LIGHT_COLORS
        if custom:
            colors = {**colors, **custom}

        if self.config:
            ui = self.config.get("ui", {}) if hasattr(self.config, "get") else {}
            if isinstance(ui, dict):
                for key in colors:
                    config_key = key.replace("_color", "").replace("_", "_")
                    if ui.get(key):
                        colors[key] = ui[key]
                if ui.get("accent_color"):
                    colors["accent_color"] = ui["accent_color"]

        font_family = self.config.get("ui.font_family", "Segoe UI") if self.config else "Segoe UI"
        font_size = self.config.get("ui.font_size", 10) if self.config else 10

        params = {
            **colors,
            "font_family": font_family,
            "font_size": font_size,
            "title_size": font_size + 6,
        }

        qss = self.BASE_QSS.format(**params)

        if self.config:
            custom_qss = self.config.get("ui.custom_qss", "")
            if custom_qss:
                qss += "\n" + custom_qss

        return qss

    def apply_theme(self, app, theme: str = "dark") -> None:
        qss = self.generate_qss(theme)
        app.setStyleSheet(qss)

    def load_qss_file(self, path: str) -> str:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def save_qss_file(self, qss: str, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(qss)

    @staticmethod
    def get_available_themes() -> list:
        themes_dir = Path(__file__).parent.parent / "themes"
        themes = ["dark", "light"]
        if themes_dir.exists():
            themes.extend([f.stem for f in themes_dir.glob("*.qss")])
        return themes
