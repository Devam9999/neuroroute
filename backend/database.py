"""Local SQLite database initialization and connection helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config import settings


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row_factory enabled."""
    target = db_path or settings.db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager that commits on success and closes the SQLite connection."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Create NeuroRoute SQLite tables if they do not already exist."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS traces (
                trace_id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                execution_mode TEXT NOT NULL,
                initial_tier TEXT NOT NULL,
                final_tier TEXT NOT NULL,
                escalated INTEGER NOT NULL,
                confidence REAL NOT NULL,
                total_latency_ms REAL NOT NULL,
                total_tokens INTEGER NOT NULL,
                estimated_cost_usd REAL NOT NULL,
                fixed_heavy_baseline_latency_ms REAL NOT NULL,
                fixed_heavy_baseline_cost_usd REAL NOT NULL,
                latency_saved_pct REAL NOT NULL,
                cost_saved_pct REAL NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS benchmark_runs (
                run_id TEXT PRIMARY KEY,
                execution_mode TEXT NOT NULL,
                total_queries INTEGER NOT NULL,
                neuroroute_avg_latency_ms REAL NOT NULL,
                fixed_avg_latency_ms REAL NOT NULL,
                latency_saved_pct REAL NOT NULL,
                neuroroute_total_cost_usd REAL NOT NULL,
                fixed_total_cost_usd REAL NOT NULL,
                cost_saved_pct REAL NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def check_db_ready(db_path: Path | None = None) -> bool:
    """Verify the SQLite database is accessible and initialized."""
    try:
        with db_session(db_path) as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False
