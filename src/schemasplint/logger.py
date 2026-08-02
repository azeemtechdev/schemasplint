"""
SQLite logging module for SchemaSplint validation attempts.
"""

import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional


class Logger:
    """Logs validation attempts to a local SQLite database and provides summary reports."""

    def __init__(self, db_path: str = "schemasplint.db") -> None:
        """Initialize the Logger and ensure the database schema exists.

        Args:
            db_path: File path to the SQLite database.
        """
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Get a connection to the SQLite database."""
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        """Create the validation_logs table if it does not exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS validation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    schema_name TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    error_types TEXT,
                    repaired INTEGER NOT NULL,
                    duration_ms REAL NOT NULL
                )
                """
            )
            conn.commit()

    def log_attempt(
        self,
        schema_name: str,
        success: bool,
        error_types: list[str],
        repaired: bool,
        duration_ms: float,
    ) -> None:
        """Log a validation attempt to SQLite.

        Args:
            schema_name: Name of the validated schema model.
            success: Whether validation succeeded.
            error_types: List of error categories detected.
            repaired: Whether auto-repair was applied.
            duration_ms: Duration of validation execution in milliseconds.
        """
        timestamp_str = datetime.now(timezone.utc).isoformat()
        errors_str = ",".join(error_types) if error_types else ""

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO validation_logs 
                (timestamp, schema_name, success, error_types, repaired, duration_ms)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp_str,
                    schema_name,
                    1 if success else 0,
                    errors_str,
                    1 if repaired else 0,
                    round(duration_ms, 3),
                ),
            )
            conn.commit()

    def get_summary(self, last_n: int = 100) -> dict[str, Any]:
        """Fetch summary stats over the last N validation runs.

        Args:
            last_n: Number of recent runs to include in analysis.

        Returns:
            Dictionary with total_runs, passed, failed, pass_rate, and repaired_count.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT success, repaired, duration_ms
                FROM validation_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (last_n,),
            )
            rows = cursor.fetchall()

        if not rows:
            return {
                "total_runs": 0,
                "passed": 0,
                "failed": 0,
                "pass_rate": 0.0,
                "repaired_count": 0,
                "avg_duration_ms": 0.0,
            }

        total_runs = len(rows)
        passed = sum(1 for row in rows if row[0] == 1)
        failed = total_runs - passed
        repaired_count = sum(1 for row in rows if row[1] == 1)
        avg_duration = sum(row[2] for row in rows) / total_runs

        return {
            "total_runs": total_runs,
            "passed": passed,
            "failed": failed,
            "pass_rate": round((passed / total_runs) * 100.0, 2),
            "repaired_count": repaired_count,
            "avg_duration_ms": round(avg_duration, 3),
        }
