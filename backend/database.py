"""Local SQLite database initialization, trace persistence, and telemetry queries."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import re
import sqlite3
from typing import Any, Iterator

import numpy as np

from config import settings
from schemas import (
    BaselineComparison,
    BenchmarkResponse,
    InferResponse,
    LatestBenchmark,
    PolicyCategoryStats,
    StepTrace,
    TelemetryResponse,
    TraceRecord,
)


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
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(traces)").fetchall()
        }
        if cols and "id" not in cols:
            conn.execute("DROP TABLE IF EXISTS traces")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS traces (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                query TEXT NOT NULL,
                route TEXT NOT NULL,
                complexity REAL NOT NULL,
                confidence REAL NOT NULL,
                escalated INTEGER NOT NULL,
                total_latency_ms REAL NOT NULL,
                total_cost_usd REAL NOT NULL,
                tokens_used INTEGER NOT NULL,
                cache_hit INTEGER NOT NULL DEFAULT 0,
                verified INTEGER NOT NULL DEFAULT 1,
                steps_json TEXT NOT NULL,
                baseline_json TEXT NOT NULL,
                payload_json TEXT NULL
            )
            """
        )
        trace_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(traces)").fetchall()
        }
        if "cache_hit" not in trace_cols:
            conn.execute(
                "ALTER TABLE traces ADD COLUMN cache_hit INTEGER NOT NULL DEFAULT 0"
            )
        if "verified" not in trace_cols:
            conn.execute(
                "ALTER TABLE traces ADD COLUMN verified INTEGER NOT NULL DEFAULT 1"
            )
        if "payload_json" not in trace_cols:
            conn.execute("ALTER TABLE traces ADD COLUMN payload_json TEXT NULL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_stats (
                category TEXT PRIMARY KEY,
                total_runs INTEGER NOT NULL,
                escalations INTEGER NOT NULL,
                dynamic_threshold REAL NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                escalated INTEGER NOT NULL,
                correct INTEGER NULL,
                trace_id TEXT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        pe_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(policy_events)").fetchall()
        }
        if "trace_id" not in pe_cols:
            conn.execute("ALTER TABLE policy_events ADD COLUMN trace_id TEXT NULL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trace_id TEXT NOT NULL,
                correct INTEGER NOT NULL,
                note TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS session_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_session_messages_sid ON session_messages(session_id, id)"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                threshold REAL NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS model_health (
                model_id TEXT PRIMARY KEY,
                total_calls INTEGER NOT NULL,
                error_count INTEGER NOT NULL,
                error_rate REAL NOT NULL,
                p95_latency_ms REAL NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS query_cache (
                cache_key TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                embedding BLOB,
                policy_category TEXT,
                budget_bucket TEXT
            )
            """
        )
        cache_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(query_cache)").fetchall()
        }
        if "expires_at" not in cache_cols:
            conn.execute("ALTER TABLE query_cache ADD COLUMN expires_at TEXT")
        if "embedding" not in cache_cols:
            conn.execute("ALTER TABLE query_cache ADD COLUMN embedding BLOB")
        if "policy_category" not in cache_cols:
            conn.execute("ALTER TABLE query_cache ADD COLUMN policy_category TEXT")
        if "budget_bucket" not in cache_cols:
            conn.execute("ALTER TABLE query_cache ADD COLUMN budget_bucket TEXT")
        conn.execute(
            "DELETE FROM query_cache WHERE cache_key NOT LIKE ?",
            (f"{settings.cache_version}|%",),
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


def save_trace(response: InferResponse, db_path: Path | None = None) -> None:
    """Persist an inference trace into the SQLite traces table."""
    steps_json = json.dumps([step.model_dump() for step in response.steps])
    baseline_json = json.dumps(response.baseline_comparison.model_dump())

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO traces (
                id,
                timestamp,
                query,
                route,
                complexity,
                confidence,
                escalated,
                total_latency_ms,
                total_cost_usd,
                tokens_used,
                cache_hit,
                verified,
                steps_json,
                baseline_json,
                payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                response.trace_id,
                response.created_at,
                response.query,
                response.route,
                response.complexity.complexity_score,
                response.confidence,
                1 if response.escalated else 0,
                response.total_latency_ms,
                response.total_cost_usd,
                response.tokens_used,
                1 if response.cache_hit else 0,
                1 if response.verified else 0,
                steps_json,
                baseline_json,
                response.model_dump_json(),
            ),
        )


def get_trace_by_id(
    trace_id: str, db_path: Path | None = None
) -> InferResponse | None:
    """Return the full InferResponse for a persisted trace_id, or None."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json FROM traces WHERE id = ?",
            (trace_id,),
        ).fetchone()
    if row is None or not row["payload_json"]:
        return None
    return InferResponse.model_validate_json(row["payload_json"])


def count_non_cache_traces(db_path: Path | None = None) -> int:
    """Return total number of non-cache traces stored in SQLite."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM traces WHERE cache_hit = 0"
        ).fetchone()
    return int(row["cnt"]) if row else 0


def get_measured_heavy_latency_avg(
    limit: int = 50, min_samples: int = 3, db_path: Path | None = None
) -> tuple[float | None, int]:
    """Return (avg_ms, sample_count) of complex + verifier latencies from recent live traces."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT steps_json, payload_json FROM traces WHERE cache_hit = 0 ORDER BY timestamp DESC"
        ).fetchall()

    samples: list[float] = []
    for row in rows:
        if not row["payload_json"] or not row["steps_json"]:
            continue
        try:
            payload = json.loads(row["payload_json"])
            if payload.get("execution_mode") != "live":
                continue
            steps = json.loads(row["steps_json"])
        except (TypeError, ValueError):
            continue

        complex_ms: float | None = None
        verifier_ms: float | None = None
        for step in steps:
            if step.get("status") != "completed":
                continue
            node_type = step.get("node_type")
            if node_type == "model" and step.get("tier") == "high_risk":
                complex_ms = float(step.get("latency_ms", 0.0))
            elif node_type == "verifier":
                verifier_ms = float(step.get("latency_ms", 0.0))

        if complex_ms is not None and verifier_ms is not None:
            samples.append(complex_ms + verifier_ms)
            if len(samples) >= limit:
                break

    if len(samples) < min_samples:
        return None, len(samples)
    return round(sum(samples) / len(samples), 2), len(samples)


def get_cached_payload(
    cache_key: str, db_path: Path | None = None
) -> dict | None:
    """Return cached InferResponse payload dict for a normalized query key, if unexpired."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json, expires_at FROM query_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if row is None:
            return None
        expires_at = row["expires_at"]
        if expires_at is not None and expires_at <= now_iso:
            conn.execute("DELETE FROM query_cache WHERE cache_key = ?", (cache_key,))
            return None
    return json.loads(row["payload_json"])


def set_cached_payload(
    cache_key: str,
    response: InferResponse,
    db_path: Path | None = None,
    embedding: bytes | None = None,
    policy_category: str | None = None,
    budget_bucket: str | None = None,
) -> None:
    """Store a completed InferResponse payload in the SQLite query cache with TTL."""
    expires_at = (
        datetime.now(timezone.utc) + timedelta(seconds=settings.cache_ttl_s)
    ).isoformat()
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO query_cache (
                cache_key, payload_json, created_at, expires_at,
                embedding, policy_category, budget_bucket
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cache_key,
                response.model_dump_json(),
                response.created_at,
                expires_at,
                embedding,
                policy_category,
                budget_bucket,
            ),
        )


def find_semantic_cache_hit(
    query_embedding: np.ndarray,
    policy_category: str,
    budget_bucket: str,
    min_sim: float,
    current_numbers: set[str],
    db_path: Path | None = None,
) -> tuple[dict, float, str] | None:
    """Brute-force cosine similarity lookup over unexpired entries in the same category/budget."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT payload_json, embedding
            FROM query_cache
            WHERE cache_key LIKE ?
              AND policy_category = ?
              AND budget_bucket = ?
              AND embedding IS NOT NULL
              AND (expires_at IS NULL OR expires_at > ?)
            """,
            (f"{settings.cache_version}|%", policy_category, budget_bucket, now_iso),
        ).fetchall()

    best_payload: dict | None = None
    best_sim = -1.0
    best_query = ""
    for row in rows:
        payload = json.loads(row["payload_json"])
        cached_query = str(payload.get("query", ""))
        cached_numbers = set(re.findall(r"-?\d+(?:\.\d+)?", cached_query))
        if current_numbers != cached_numbers:
            continue
        cand_vec = np.frombuffer(row["embedding"], dtype=np.float32)
        if cand_vec.shape != query_embedding.shape:
            continue
        sim = float(np.dot(query_embedding, cand_vec))
        if sim >= min_sim and sim > best_sim:
            best_sim = sim
            best_payload = payload
            best_query = cached_query

    if best_payload is None:
        return None
    return best_payload, round(best_sim, 4), best_query


def clear_query_cache(db_path: Path | None = None) -> int:
    """Delete all entries from query_cache and return the number of rows removed."""
    with db_session(db_path) as conn:
        cursor = conn.execute("DELETE FROM query_cache")
        return int(cursor.rowcount)


def get_telemetry(
    db_path: Path | None = None, recent_limit: int = 25
) -> TelemetryResponse:
    """Compute aggregate KPIs across all persisted traces and return recent traces."""
    from policy import get_all_policies

    route_breakdown: dict[str, int] = {"fast": 0, "moderate": 0, "high_risk": 0}
    from benchmark import get_benchmark_metadata

    benchmark_size, benchmark_categories = get_benchmark_metadata()
    learned_policies = get_all_policies(db_path)
    latest_benchmark_dict = get_latest_benchmark(db_path)
    latest_benchmark = (
        LatestBenchmark(**latest_benchmark_dict)
        if latest_benchmark_dict is not None
        else None
    )

    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                id,
                timestamp,
                query,
                route,
                complexity,
                confidence,
                escalated,
                total_latency_ms,
                total_cost_usd,
                tokens_used,
                cache_hit,
                steps_json,
                baseline_json
            FROM traces
            ORDER BY timestamp DESC, rowid DESC
            """
        ).fetchall()

    total_requests = len(rows)
    if total_requests == 0:
        return TelemetryResponse(
            total_requests=0,
            cache_hits=0,
            avg_latency_ms=0.0,
            total_cost_usd=0.0,
            baseline_cost_usd=0.0,
            cost_saved_pct=0.0,
            latency_saved_pct=0.0,
            escalation_rate=0.0,
            route_breakdown=route_breakdown,
            learned_policies=learned_policies,
            recent_traces=[],
            latest_benchmark=latest_benchmark,
            benchmark_size=benchmark_size,
            benchmark_categories=benchmark_categories,
        )

    total_latency_ms = 0.0
    total_cost_usd = 0.0
    baseline_cost_usd = 0.0
    baseline_latency_ms = 0.0
    escalated_count = 0
    cache_hits = 0
    recent_traces: list[TraceRecord] = []

    for idx, row in enumerate(rows):
        route = row["route"]
        route_breakdown[route] = route_breakdown.get(route, 0) + 1

        lat = float(row["total_latency_ms"])
        cost = float(row["total_cost_usd"])
        total_latency_ms += lat
        total_cost_usd += cost

        if int(row["escalated"]):
            escalated_count += 1
        is_cache_hit = bool(row["cache_hit"])
        if is_cache_hit:
            cache_hits += 1

        baseline_data = json.loads(row["baseline_json"])
        baseline_cost_usd += float(baseline_data.get("fixed_heavy_cost_usd", 0.0))
        baseline_latency_ms += float(baseline_data.get("fixed_heavy_latency_ms", 0.0))

        if idx < recent_limit:
            steps_data = json.loads(row["steps_json"])
            recent_traces.append(
                TraceRecord(
                    id=row["id"],
                    timestamp=row["timestamp"],
                    query=row["query"],
                    route=route,
                    complexity=float(row["complexity"]),
                    confidence=float(row["confidence"]),
                    escalated=bool(row["escalated"]),
                    total_latency_ms=lat,
                    total_cost_usd=cost,
                    tokens_used=int(row["tokens_used"]),
                    cache_hit=is_cache_hit,
                    steps=[StepTrace(**s) for s in steps_data],
                    baseline_comparison=BaselineComparison(**baseline_data),
                )
            )

    avg_latency_ms = round(total_latency_ms / total_requests, 2)
    total_cost_rounded = round(total_cost_usd, 8)
    baseline_cost_rounded = round(baseline_cost_usd, 8)

    cost_saved_pct = (
        round(((baseline_cost_usd - total_cost_usd) / baseline_cost_usd) * 100.0, 2)
        if baseline_cost_usd > 0
        else 0.0
    )
    latency_saved_pct = (
        round(
            ((baseline_latency_ms - total_latency_ms) / baseline_latency_ms) * 100.0,
            2,
        )
        if baseline_latency_ms > 0
        else 0.0
    )
    escalation_rate = round((escalated_count / total_requests) * 100.0, 2)

    return TelemetryResponse(
        total_requests=total_requests,
        cache_hits=cache_hits,
        avg_latency_ms=avg_latency_ms,
        total_cost_usd=total_cost_rounded,
        baseline_cost_usd=baseline_cost_rounded,
        cost_saved_pct=cost_saved_pct,
        latency_saved_pct=latency_saved_pct,
        escalation_rate=escalation_rate,
        route_breakdown=route_breakdown,
        learned_policies=learned_policies,
        recent_traces=recent_traces,
        latest_benchmark=latest_benchmark,
        benchmark_size=benchmark_size,
        benchmark_categories=benchmark_categories,
    )


def get_latest_benchmark(db_path: Path | None = None) -> dict[str, Any] | None:
    """Return a summary dict for the most recent benchmark run, or None if none exist."""
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                total_queries,
                neuroroute_avg_latency_ms,
                fixed_avg_latency_ms,
                latency_saved_pct,
                neuroroute_total_cost_usd,
                fixed_total_cost_usd,
                cost_saved_pct,
                payload_json,
                created_at
            FROM benchmark_runs
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """
        ).fetchone()
    if row is None:
        return None
    payload: dict[str, Any] = {}
    if row["payload_json"]:
        try:
            payload = json.loads(row["payload_json"])
        except json.JSONDecodeError:
            payload = {}
    return {
        "run_at": str(payload.get("created_at") or row["created_at"]),
        "total_queries": int(payload.get("total_queries", row["total_queries"])),
        "accuracy_pct": float(payload.get("accuracy_pct", 100.0)),
        "route_breakdown": dict(payload.get("route_breakdown") or {}),
        "neuroroute_total_cost_usd": float(
            payload.get("neuroroute_total_cost_usd", row["neuroroute_total_cost_usd"])
        ),
        "fixed_total_cost_usd": float(
            payload.get("fixed_total_cost_usd", row["fixed_total_cost_usd"])
        ),
        "neuroroute_avg_latency_ms": float(
            payload.get("neuroroute_avg_latency_ms", row["neuroroute_avg_latency_ms"])
        ),
        "fixed_avg_latency_ms": float(
            payload.get("fixed_avg_latency_ms", row["fixed_avg_latency_ms"])
        ),
        "cost_saved_pct": float(payload.get("cost_saved_pct", row["cost_saved_pct"])),
        "latency_saved_pct": float(
            payload.get("latency_saved_pct", row["latency_saved_pct"])
        ),
        "escalation_rate": float(payload.get("escalation_rate", 0.0)),
    }


def save_benchmark_run(
    benchmark: BenchmarkResponse, db_path: Path | None = None
) -> None:
    """Persist a benchmark suite run into the SQLite benchmark_runs table."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO benchmark_runs (
                run_id,
                execution_mode,
                total_queries,
                neuroroute_avg_latency_ms,
                fixed_avg_latency_ms,
                latency_saved_pct,
                neuroroute_total_cost_usd,
                fixed_total_cost_usd,
                cost_saved_pct,
                payload_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                benchmark.run_id,
                benchmark.execution_mode,
                benchmark.total_queries,
                benchmark.neuroroute_avg_latency_ms,
                benchmark.fixed_avg_latency_ms,
                benchmark.latency_saved_pct,
                benchmark.neuroroute_total_cost_usd,
                benchmark.fixed_total_cost_usd,
                benchmark.cost_saved_pct,
                benchmark.model_dump_json(),
                benchmark.created_at,
            ),
        )


def get_session_history(
    session_id: str, limit: int = 6, db_path: Path | None = None
) -> list[dict[str, str]]:
    """Return up to the last `limit` messages for `session_id` in chronological order."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT role, content
            FROM session_messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def append_session_messages(
    session_id: str,
    user_query: str,
    assistant_answer: str,
    db_path: Path | None = None,
) -> None:
    """Persist a user query and assistant answer pair for `session_id`."""
    now = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO session_messages (session_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            [
                (session_id, "user", user_query, now),
                (session_id, "assistant", assistant_answer, now),
            ],
        )
