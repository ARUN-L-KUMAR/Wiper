"""Dashboard page with real-time system monitoring."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QScrollArea, QFrame,
)
from PyQt6.QtCore import QTimer, QElapsedTimer

from widgets.common import StatCard, SectionHeader, ActionButton
from utils.file_utils import format_size


class DashboardPage(QWidget):
    """Main dashboard with live system stats and quick actions."""

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self._setup_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_stats)
        self._timer.setInterval(3000)
        self._rec_timer = QElapsedTimer()
        self._rec_timer.start()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start()
        QTimer.singleShot(0, self.refresh_stats)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def _setup_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(SectionHeader(
            "Dashboard",
            "Real-time system monitoring and cleanup recommendations"
        ))

        # Stat cards row
        cards_layout = QGridLayout()
        cards_layout.setSpacing(16)

        self.ram_card = StatCard("RAM Usage", "0%", "💾")
        self.cpu_card = StatCard("CPU Usage", "0%", "⚡")
        self.disk_card = StatCard("Disk Usage", "0%", "💿")
        self.gpu_card = StatCard("GPU Usage", "N/A", "🎮")
        self.junk_card = StatCard("Total Junk", "0 B", "🗑️")
        self.browser_card = StatCard("Browser Junk", "0 B", "🌐")
        self.apps_card = StatCard("Installed Apps", "0", "📦")
        self.process_card = StatCard("Processes", "0", "⚙️")

        cards_layout.addWidget(self.ram_card, 0, 0)
        cards_layout.addWidget(self.cpu_card, 0, 1)
        cards_layout.addWidget(self.disk_card, 0, 2)
        cards_layout.addWidget(self.gpu_card, 0, 3)
        cards_layout.addWidget(self.junk_card, 1, 0)
        cards_layout.addWidget(self.browser_card, 1, 1)
        cards_layout.addWidget(self.apps_card, 1, 2)
        cards_layout.addWidget(self.process_card, 1, 3)
        layout.addLayout(cards_layout)

        # Quick actions
        actions_header = QLabel("Quick Actions")
        actions_header.setStyleSheet("font-size: 14pt; font-weight: bold; margin-top: 8px;")
        layout.addWidget(actions_header)

        actions_row = QHBoxLayout()
        self.btn_quick_clean = ActionButton("Quick System Clean", "primary")
        self.btn_ram = ActionButton("Optimize RAM", "secondary")
        self.btn_browser = ActionButton("Clean Browsers", "secondary")
        self.btn_scan = ActionButton("Scan Apps", "secondary")
        actions_row.addWidget(self.btn_quick_clean)
        actions_row.addWidget(self.btn_ram)
        actions_row.addWidget(self.btn_browser)
        actions_row.addWidget(self.btn_scan)
        actions_row.addStretch()
        layout.addLayout(actions_row)

        # Recommendations
        rec_header = QLabel("Cleanup Recommendations")
        rec_header.setStyleSheet("font-size: 14pt; font-weight: bold; margin-top: 8px;")
        layout.addWidget(rec_header)

        self.recommendations_frame = QFrame()
        self.recommendations_frame.setProperty("class", "card")
        self.rec_layout = QVBoxLayout(self.recommendations_frame)
        self.rec_label = QLabel("Scanning for recommendations...")
        self.rec_label.setWordWrap(True)
        self.rec_layout.addWidget(self.rec_label)
        layout.addWidget(self.recommendations_frame)

        layout.addStretch()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

        self.btn_quick_clean.clicked.connect(self._quick_clean)
        self.btn_ram.clicked.connect(self._optimize_ram)
        self.btn_browser.clicked.connect(self._clean_browsers)
        self.btn_scan.clicked.connect(self._scan_apps)

    def refresh_stats(self):
        monitor = self.services.get("monitor")
        if not monitor:
            return

        stats = monitor.get_full_stats()
        ram = stats["ram"]
        self.ram_card.set_value(f"{ram['usage_percent']:.0f}%", f"{ram['used_gb']:.1f} / {ram['total_gb']:.1f} GB")

        cpu = stats["cpu"]
        self.cpu_card.set_value(f"{cpu['usage_percent']:.0f}%", f"{cpu['cores_logical']} cores")

        disk = stats["disk"]
        self.disk_card.set_value(f"{disk['usage_percent']:.0f}%", f"{disk['free_gb']:.1f} GB free")

        gpu = stats.get("gpu", {})
        if gpu.get("name") and gpu["name"] != "N/A":
            self.gpu_card.set_value(f"{gpu.get('usage_percent', 0):.0f}%", gpu.get("name", ""))
        else:
            self.gpu_card.set_value("N/A", "No GPU detected")

        self.process_card.set_value(str(stats.get("process_count", 0)))

        detector = self.services.get("detector")
        if detector and detector.app_count > 0:
            self.apps_card.set_value(str(detector.app_count))
            self.junk_card.set_value(format_size(detector.total_cache_size))

        browser = self.services.get("browser")
        if browser:
            junk = browser.analyze_browser_junk()
            self.browser_card.set_value(junk.get("total_formatted", "0 B"))

        if self._rec_timer.elapsed() > 10000 or not self.rec_label.text():
            self._rec_timer.restart()
            self._update_recommendations(stats)

    def _update_recommendations(self, stats):
        recs = []
        ram = stats.get("ram", {})
        if ram.get("usage_percent", 0) > 80:
            recs.append("• High RAM usage detected — consider optimizing memory")
        disk = stats.get("disk", {})
        if disk.get("usage_percent", 0) > 90:
            recs.append("• Disk space is low — run system cleanup")
        if ram.get("usage_percent", 0) > 60:
            recs.append("• Browser cache cleanup recommended")

        detector = self.services.get("detector")
        if detector:
            high_score = [a for a in detector._apps.values() if a.get("cleanup_score", 0) > 50]
            if high_score:
                names = ", ".join(a["name"] for a in high_score[:5])
                recs.append(f"• High cleanup score apps: {names}")

        if not recs:
            recs.append("• System looks healthy — no immediate actions needed")
        text = "\n".join(recs)
        if self.rec_label.text() != text:
            self.rec_label.setText(text)

    def _quick_clean(self):
        engine = self.services.get("cleaning")
        if engine and self.worker:
            self.btn_quick_clean.setEnabled(False)
            self.worker.run(engine.clean_system, on_finished=lambda r: self._on_clean_done(r))

    def _optimize_ram(self):
        ram = self.services.get("ram")
        if ram and self.worker:
            self.btn_ram.setEnabled(False)
            self.worker.run(ram.optimize, on_finished=lambda r: self._on_ram_done(r))

    def _clean_browsers(self):
        browser = self.services.get("browser")
        if browser and self.worker:
            self.btn_browser.setEnabled(False)
            self.worker.run(browser.clean_all_browsers, on_finished=lambda r: self._on_browser_done(r))

    def _scan_apps(self):
        detector = self.services.get("detector")
        if detector and self.worker:
            self.btn_scan.setEnabled(False)
            self.worker.run(detector.scan_all, on_finished=lambda r: self._on_scan_done(r))

    def _on_clean_done(self, result):
        self.btn_quick_clean.setEnabled(True)
        freed = result.get("total_freed_formatted", "0 B")
        self.rec_label.setText(f"System cleanup complete! Freed: {freed}")

    def _on_ram_done(self, result):
        self.btn_ram.setEnabled(True)
        freed = result.get("memory_freed_mb", 0)
        self.rec_label.setText(f"RAM optimization complete! Freed: {freed:.1f} MB")

    def _on_browser_done(self, result):
        self.btn_browser.setEnabled(True)
        freed = result.get("total_freed_formatted", "0 B")
        self.rec_label.setText(f"Browser cleanup complete! Freed: {freed}")

    def _on_scan_done(self, result):
        self.btn_scan.setEnabled(True)
        self.refresh_stats()
        self.rec_label.setText(f"App scan complete! Found {len(result)} applications.")
