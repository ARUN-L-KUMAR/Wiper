"""SQLite database manager for logs and analytics."""

import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional


class DatabaseManager:
    """Manages SQLite database for logs, history, and analytics."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or str(Path(__file__).parent.parent / "logs" / "app.db")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS cleanup_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT,
                    size_bytes INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'success',
                    details TEXT
                );
                CREATE TABLE IF NOT EXISTS error_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    source TEXT,
                    message TEXT NOT NULL,
                    traceback TEXT
                );
                CREATE TABLE IF NOT EXISTS deleted_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    size_bytes INTEGER DEFAULT 0,
                    recovered INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS automation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    profile_name TEXT NOT NULL,
                    status TEXT DEFAULT 'success',
                    actions_run INTEGER DEFAULT 0,
                    size_freed INTEGER DEFAULT 0,
                    details TEXT
                );
                CREATE TABLE IF NOT EXISTS app_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    app_name TEXT UNIQUE NOT NULL,
                    data_json TEXT NOT NULL,
                    last_scan TEXT
                );
            """)

    def log_cleanup(self, action: str, target: str = "", size_bytes: int = 0,
                    status: str = "success", details: str = "") -> None:
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO cleanup_logs (timestamp, action, target, size_bytes, status, details) VALUES (?, ?, ?, ?, ?, ?)",
                (datetime.now().isoformat(), action, target, size_bytes, status, details),
            )

    def log_error(self, source: str, message: str, traceback_str: str = "") -> None:
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO error_logs (timestamp, source, message, traceback) VALUES (?, ?, ?, ?)",
                (datetime.now().isoformat(), source, message, traceback_str),
            )

    def log_deleted_file(self, file_path: str, size_bytes: int = 0) -> None:
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO deleted_files (timestamp, file_path, size_bytes) VALUES (?, ?, ?)",
                (datetime.now().isoformat(), file_path, size_bytes),
            )

    def log_automation(self, profile_name: str, status: str = "success",
                       actions_run: int = 0, size_freed: int = 0, details: str = "") -> None:
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO automation_history (timestamp, profile_name, status, actions_run, size_freed, details) VALUES (?, ?, ?, ?, ?, ?)",
                (datetime.now().isoformat(), profile_name, status, actions_run, size_freed, details),
            )

    def get_cleanup_logs(self, limit: int = 100) -> List[Dict]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM cleanup_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_error_logs(self, limit: int = 100) -> List[Dict]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM error_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_automation_history(self, limit: int = 50) -> List[Dict]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM automation_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_analytics(self) -> Dict:
        with self._get_conn() as conn:
            total_cleaned = conn.execute(
                "SELECT COALESCE(SUM(size_bytes), 0) as total FROM cleanup_logs WHERE status='success'"
            ).fetchone()["total"]
            total_actions = conn.execute(
                "SELECT COUNT(*) as count FROM cleanup_logs"
            ).fetchone()["count"]
            total_automations = conn.execute(
                "SELECT COUNT(*) as count FROM automation_history"
            ).fetchone()["count"]
            total_errors = conn.execute(
                "SELECT COUNT(*) as count FROM error_logs"
            ).fetchone()["count"]
            return {
                "total_cleaned_bytes": total_cleaned,
                "total_actions": total_actions,
                "total_automations": total_automations,
                "total_errors": total_errors,
            }

    def cache_app_data(self, app_name: str, data: dict) -> None:
        with self._get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_cache (app_name, data_json, last_scan) VALUES (?, ?, ?)",
                (app_name, json.dumps(data), datetime.now().isoformat()),
            )

    def get_cached_app(self, app_name: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT data_json FROM app_cache WHERE app_name = ?", (app_name,)
            ).fetchone()
            return json.loads(row["data_json"]) if row else None

    def export_report_csv(self, path: str) -> None:
        import csv
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM cleanup_logs ORDER BY id DESC").fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            if rows:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows([dict(r) for r in rows])

    def export_report_json(self, path: str) -> None:
        data = {
            "analytics": self.get_analytics(),
            "cleanup_logs": self.get_cleanup_logs(1000),
            "automation_history": self.get_automation_history(100),
            "exported_at": datetime.now().isoformat(),
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
