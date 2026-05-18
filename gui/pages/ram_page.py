"""RAM optimizer page."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QCheckBox, QGroupBox,
    QScrollArea, QFrame, QTableWidget, QTableWidgetItem,
    QHeaderView, QLabel,
)
from PyQt6.QtCore import QTimer

from widgets.common import ActionButton, SectionHeader, ProgressCard, StatCard


class RAMOptimizerPage(QWidget):
    """RAM optimization and process monitoring."""

    def __init__(self, services: dict, worker_manager=None, parent=None):
        super().__init__(parent)
        self.services = services
        self.worker = worker_manager
        self._setup_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_memory)
        self._timer.setInterval(5000)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start()
        QTimer.singleShot(0, self._refresh_memory)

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
        layout.setSpacing(16)

        layout.addWidget(SectionHeader("RAM Optimizer", "Free memory and optimize background processes"))

        # Memory stats
        stats_row = QHBoxLayout()
        self.total_card = StatCard("Total RAM", "0 GB")
        self.used_card = StatCard("Used RAM", "0 GB")
        self.available_card = StatCard("Available", "0 GB")
        self.percent_card = StatCard("Usage", "0%")
        stats_row.addWidget(self.total_card)
        stats_row.addWidget(self.used_card)
        stats_row.addWidget(self.available_card)
        stats_row.addWidget(self.percent_card)
        layout.addLayout(stats_row)

        # Options
        options_group = QGroupBox("Optimization Options")
        opt_layout = QVBoxLayout(options_group)
        self.chk_working_set = QCheckBox("Empty process working sets")
        self.chk_working_set.setChecked(True)
        self.chk_idle = QCheckBox("Terminate idle background processes")
        self.chk_compress = QCheckBox("Compress memory")
        self.chk_compress.setChecked(True)
        self.chk_priority = QCheckBox("Adjust background process priorities")
        for chk in [self.chk_working_set, self.chk_idle, self.chk_compress, self.chk_priority]:
            opt_layout.addWidget(chk)
        layout.addWidget(options_group)

        self.progress = ProgressCard("Optimizing RAM...")
        self.progress.hide()
        layout.addWidget(self.progress)

        self.result_label = QLabel("")
        layout.addWidget(self.result_label)

        btn_row = QHBoxLayout()
        self.btn_optimize = ActionButton("Optimize RAM Now", "primary")
        self.btn_optimize.clicked.connect(self._optimize)
        btn_row.addWidget(self.btn_optimize)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Top memory processes
        layout.addWidget(QLabel("Top Memory Consumers"))
        self.process_table = QTableWidget()
        self.process_table.setColumnCount(4)
        self.process_table.setHorizontalHeaderLabels(["Process", "PID", "Memory (MB)", "CPU %"])
        self.process_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.process_table.setMaximumHeight(300)
        layout.addWidget(self.process_table)

        layout.addStretch()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _refresh_memory(self):
        ram_svc = self.services.get("ram")
        if not ram_svc:
            return
        stats = ram_svc.get_memory_stats()
        self.total_card.set_value(f"{stats['total_mb'] / 1024:.1f} GB")
        self.used_card.set_value(f"{stats['used_mb'] / 1024:.1f} GB")
        self.available_card.set_value(f"{stats['available_mb'] / 1024:.1f} GB")
        self.percent_card.set_value(f"{stats['percent']:.0f}%")

        processes = ram_svc.get_top_memory_processes(15)
        self.process_table.setUpdatesEnabled(False)
        try:
            self.process_table.setRowCount(len(processes))
            for row, proc in enumerate(processes):
                for col, text in enumerate([
                    proc.get("name", ""),
                    str(proc.get("pid", "")),
                    f"{proc.get('memory_mb', 0):.1f}",
                    f"{proc.get('cpu_percent', 0):.1f}",
                ]):
                    item = self.process_table.item(row, col)
                    if item is None:
                        item = QTableWidgetItem(text)
                        self.process_table.setItem(row, col, item)
                    elif item.text() != text:
                        item.setText(text)
        finally:
            self.process_table.setUpdatesEnabled(True)

    def _get_options(self) -> dict:
        return {
            "cleanup_memory": self.chk_working_set.isChecked(),
            "kill_idle": self.chk_idle.isChecked(),
            "compress_memory": self.chk_compress.isChecked(),
            "adjust_priorities": self.chk_priority.isChecked(),
        }

    def _optimize(self):
        ram_svc = self.services.get("ram")
        if ram_svc and self.worker:
            self.progress.show()
            self.btn_optimize.setEnabled(False)
            options = self._get_options()
            self.worker.run(
                ram_svc.optimize, options,
                on_finished=self._on_optimize_done,
            )

    def _on_optimize_done(self, result):
        self.progress.hide()
        self.btn_optimize.setEnabled(True)
        before = result.get("before", {})
        after = result.get("after", {})
        freed = result.get("memory_freed_mb", 0)
        self.result_label.setText(
            f"Optimization complete!\n"
            f"Before: {before.get('available_mb', 0):.0f} MB available\n"
            f"After: {after.get('available_mb', 0):.0f} MB available\n"
            f"Freed: {freed:.1f} MB | Processes killed: {result.get('processes_killed', 0)}"
        )
        self._refresh_memory()
