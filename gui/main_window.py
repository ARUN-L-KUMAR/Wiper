"""Main application window."""

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QLabel, QFrame, QLineEdit,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

from gui.theme_engine import ThemeEngine
from core.worker_manager import WorkerManager
from core.plugin_manager import PluginManager
from services.system_monitor import SystemMonitor
from services.app_detector import AppDetector
from services.cleaning_engine import CleaningEngine
from services.browser_cleaner import BrowserCleaner
from services.ram_optimizer import RAMOptimizer
from services.safety_manager import SafetyManager
from services.uninstaller import UninstallerService
from services.automation_engine import AutomationEngine
from services.backup_manager import BackupManager
from widgets.common import SidebarButton, SearchBar

from gui.pages.dashboard import DashboardPage
from gui.pages.apps_panel import AppsPanelPage
from gui.pages.app_control import AppControlPage
from gui.pages.system_cleaner import SystemCleanerPage
from gui.pages.browser_page import BrowserCleanerPage
from gui.pages.ram_page import RAMOptimizerPage
from gui.pages.automation_page import AutomationPage
from gui.pages.settings_page import SettingsPage
from gui.pages.logs_page import LogsPage


class MainWindow(QMainWindow):
    """Main application window with sidebar navigation."""

    NAV_ITEMS = [
        ("dashboard", "Dashboard", "📊"),
        ("apps", "Applications", "📦"),
        ("app_control", "App Control", "🎯"),
        ("system", "System Cleaner", "🧹"),
        ("browser", "Browser Cleaner", "🌐"),
        ("ram", "RAM Optimizer", "💾"),
        ("automation", "Automation", "⚡"),
        ("logs", "Logs & Reports", "📋"),
        ("settings", "Settings", "⚙️"),
    ]

    def __init__(self, config, events, db):
        super().__init__()
        self.config = config
        self.events = events
        self.db = db

        self.setWindowTitle("PC Optimizer Pro")
        self.setMinimumSize(1280, 800)
        self.resize(1400, 900)

        self.worker_manager = WorkerManager(max_threads=4)
        self.theme_engine = ThemeEngine(config)
        self._last_applied_qss: str | None = None
        self._init_services()
        self._setup_ui()
        self._apply_theme()

        opacity = config.get("ui.window_transparency", 1.0)
        if opacity < 1.0:
            self.setWindowOpacity(opacity)

    def _init_services(self):
        self.safety = SafetyManager(self.config, self.db)
        self.monitor = SystemMonitor()
        self.detector = AppDetector(self.config)
        self.cleaning = CleaningEngine(self.config, self.db, self.safety)
        self.browser = BrowserCleaner(self.config, self.db)
        self.ram = RAMOptimizer(self.config, self.db)
        self.uninstaller = UninstallerService(self.config, self.db, self.safety, self.cleaning)
        self.automation = AutomationEngine(
            self.config, self.db, self.cleaning, self.ram, self.browser, self.detector
        )
        self.backup = BackupManager()
        self.plugins = PluginManager()
        # Load plugins after UI is shown (avoids blocking startup)
        QTimer.singleShot(500, self.plugins.load_all)

        self.services = {
            "config": self.config,
            "db": self.db,
            "monitor": self.monitor,
            "detector": self.detector,
            "cleaning": self.cleaning,
            "browser": self.browser,
            "ram": self.ram,
            "safety": self.safety,
            "uninstaller": self.uninstaller,
            "automation": self.automation,
            "backup": self.backup,
            "plugins": self.plugins,
        }

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(self.config.get("ui.sidebar_width", 240))
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 16)
        sidebar_layout.setSpacing(4)

        logo = QLabel("PC Optimizer Pro")
        logo.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        logo.setStyleSheet("padding: 8px 12px; margin-bottom: 8px;")
        sidebar_layout.addWidget(logo)

        self.nav_buttons = {}
        for key, label, icon in self.NAV_ITEMS:
            btn = SidebarButton(label, icon)
            btn.clicked.connect(lambda checked, k=key: self._navigate(k))
            sidebar_layout.addWidget(btn)
            self.nav_buttons[key] = btn

        sidebar_layout.addStretch()

        admin_label = QLabel("Admin" if self.safety.is_admin else "Standard User")
        admin_label.setStyleSheet("padding: 8px; font-size: 9pt; opacity: 0.7;")
        sidebar_layout.addWidget(admin_label)

        main_layout.addWidget(sidebar)

        # Content area
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Header
        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 0, 24, 0)

        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("headerTitle")
        header_layout.addWidget(self.page_title)
        header_layout.addStretch()

        self.global_search = SearchBar("Search everywhere...")
        self.global_search.setMaximumWidth(300)
        self.global_search.search_changed.connect(self._global_search)
        header_layout.addWidget(self.global_search)

        content_layout.addWidget(header)

        # Pages
        self.stack = QStackedWidget()
        self.pages = {}

        page_classes = {
            "dashboard": DashboardPage,
            "apps": AppsPanelPage,
            "app_control": AppControlPage,
            "system": SystemCleanerPage,
            "browser": BrowserCleanerPage,
            "ram": RAMOptimizerPage,
            "automation": AutomationPage,
            "logs": LogsPage,
            "settings": SettingsPage,
        }

        for key, cls in page_classes.items():
            if key in ("settings",):
                page = cls(self.services)
            elif key in ("logs",):
                page = cls(self.services)
            else:
                page = cls(self.services, self.worker_manager)
            self.pages[key] = page
            self.stack.addWidget(page)

        # Connect app selection
        self.pages["apps"].app_selected.connect(self._on_app_selected)

        # Settings theme callback
        self.pages["settings"].theme_changed = self._apply_theme

        content_layout.addWidget(self.stack, stretch=1)
        main_layout.addWidget(content, stretch=1)

        self._navigate("dashboard")

    def _navigate(self, key: str):
        titles = {k: label for k, label, _ in self.NAV_ITEMS}
        self.page_title.setText(titles.get(key, key))

        for k, btn in self.nav_buttons.items():
            btn.setChecked(k == key)

        if key in self.pages:
            self.stack.setCurrentWidget(self.pages[key])

    def _on_app_selected(self, app: dict):
        self.pages["app_control"].load_app(app)
        self._navigate("app_control")

    def _global_search(self, query: str):
        if not query:
            return
        self._navigate("apps")
        apps_page = self.pages["apps"]
        apps_page.search.setText(query)
        apps_page._filter_apps()

    def _apply_theme(self):
        theme = self.config.get("ui.theme", "dark")
        qss = self.theme_engine.generate_qss(theme)
        if qss != self._last_applied_qss:
            self._last_applied_qss = qss
            self.setStyleSheet(qss)

        font_family = self.config.get("ui.font_family", "Segoe UI")
        font_size = self.config.get("ui.font_size", 10)
        from PyQt6.QtWidgets import QApplication
        QApplication.instance().setFont(QFont(font_family, font_size))

        opacity = self.config.get("ui.window_transparency", 1.0)
        self.setWindowOpacity(opacity)

    def closeEvent(self, event):
        self.automation.stop_scheduler()
        self.worker_manager.wait_for_done(5000)
        event.accept()
