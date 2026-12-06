"""Online Self-Optimizing Policy Engine with two-way windowed EMA adaptation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from config import settings
from database import db_session
from schemas import PolicyCategoryStats, PolicyHistoryEntry, RoutePath

PolicyCategory = Literal["simple", "rag_policy", "math_logic", "ambiguous"]

CATEGORIES: tuple[PolicyCategory, ...] = (
    "simple",
    "rag_policy",
    "math_logic",
    "ambiguous",
)

_AMBIGUITY_MARKERS = (
    "maybe",
    "unclear",
    "ambiguous",
    "contradict",
    "edge case",
    "not sure",
    "escalate",
    "trick",
    "hidden",
    "or should",
    "depends",
)


def classify_query_category(
    query: str, initial_route: RoutePath, signals: list[str]
) -> PolicyCategory:
    """Map an incoming query and its estimator signals to one of 4 policy categories."""
    lower = query.lower()
    if any(marker in lower for marker in _AMBIGUITY_MARKERS):
        return "ambiguous"
    if "conflicting_conditions" in signals:
        return "ambiguous"
    if initial_route == "high_risk" or "numeric_computation" in signals:
        return "math_logic"
    if initial_route == "moderate" or any(
        s.startswith("domain_docs:") for s in signals
    ):
        return "rag_policy"
    return "simple"


def _row_to_stats(row, rated_count: int = 0, correct_count: int = 0) -> PolicyCategoryStats:
    total = int(row["total_runs"])
    esc = int(row["escalations"])
    rate = round(esc / total, 4) if total > 0 else 0.0
    user_acc = round(correct_count / rated_count, 4) if rated_count > 0 else None
    return PolicyCategoryStats(
        category=row["category"],
        total_runs=total,
        escalations=esc,
        escalation_rate=rate,
        dynamic_threshold=float(row["dynamic_threshold"]),
        rated_count=rated_count,
        correct_count=correct_count,
        user_accuracy=user_acc,
        updated_at=row["updated_at"],
    )


def ensure_policy_rows(db_path: Path | None = None) -> None:
    """Seed default policy rows for all 4 categories if missing."""
    now = datetime.now(timezone.utc).isoformat()
    default_thresh = settings.confidence_threshold
    with db_session(db_path) as conn:
        for cat in CATEGORIES:
            conn.execute(
                """
                INSERT OR IGNORE INTO policy_stats (
                    category, total_runs, escalations, dynamic_threshold, updated_at
                )
                VALUES (?, 0, 0, ?, ?)
                """,
                (cat, default_thresh, now),
            )


def _feedback_counts(conn, category: str) -> tuple[int, int]:
    r = conn.execute(
        """
        SELECT
            COUNT(*) AS rated,
            COALESCE(SUM(CASE WHEN correct = 1 THEN 1 ELSE 0 END), 0) AS ok
        FROM policy_events
        WHERE category = ? AND correct IS NOT NULL
        """,
        (category,),
    ).fetchone()
    if r is None:
        return 0, 0
    return int(r["rated"]), int(r["ok"])


def get_category_policy(
    category: PolicyCategory, db_path: Path | None = None
) -> PolicyCategoryStats:
    """Fetch current learned policy stats for a single category."""
    ensure_policy_rows(db_path)
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM policy_stats WHERE category = ?", (category,)
        ).fetchone()
        rated, ok = _feedback_counts(conn, category)
    return _row_to_stats(row, rated_count=rated, correct_count=ok)


def get_all_policies(db_path: Path | None = None) -> list[PolicyCategoryStats]:
    """Return learned policy stats for all categories in canonical order."""
    ensure_policy_rows(db_path)
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT * FROM policy_stats").fetchall()
        by_cat = {}
        for row in rows:
            cat = row["category"]
            rated, ok = _feedback_counts(conn, cat)
            by_cat[cat] = _row_to_stats(row, rated_count=rated, correct_count=ok)
    return [by_cat[cat] for cat in CATEGORIES if cat in by_cat]


def _compute_ema(values: list[int], alpha: float = 0.2) -> float:
    ema = float(values[0])
    for v in values[1:]:
        ema = alpha * float(v) + (1.0 - alpha) * ema
    return ema


def record_policy_outcome(
    category: PolicyCategory,
    escalated: bool,
    db_path: Path | None = None,
    trace_id: str | None = None,
) -> PolicyCategoryStats:
    """
    Record an outcome in policy_events and apply two-way windowed EMA adaptation:
    Over the last POLICY_WINDOW events (min 5), if EMA > 0.25 lower threshold by 0.05;
    if EMA < 0.10 raise threshold by 0.05; clamped to [0.45, 0.85].
    """
    ensure_policy_rows(db_path)
    now = datetime.now(timezone.utc).isoformat()
    esc_int = 1 if escalated else 0

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO policy_events (category, escalated, correct, trace_id, created_at)
            VALUES (?, ?, NULL, ?, ?)
            """,
            (category, esc_int, trace_id, now),
        )
        row = conn.execute(
            "SELECT * FROM policy_stats WHERE category = ?", (category,)
        ).fetchone()
        total_runs = int(row["total_runs"]) + 1
        escalations = int(row["escalations"]) + esc_int
        threshold = float(row["dynamic_threshold"])

        window_rows = conn.execute(
            """
            SELECT escalated FROM (
                SELECT id, escalated FROM policy_events
                WHERE category = ?
                ORDER BY id DESC
                LIMIT ?
            ) ORDER BY id ASC
            """,
            (category, settings.policy_window),
        ).fetchall()

        if len(window_rows) >= 5:
            ema_rate = _compute_ema([int(r["escalated"]) for r in window_rows], alpha=0.2)
            new_threshold = threshold
            reason = ""
            if ema_rate > 0.25:
                new_threshold = max(0.45, round(threshold - 0.05, 2))
                reason = f"ema_high:{ema_rate:.3f}"
            elif ema_rate < 0.10:
                new_threshold = min(0.85, round(threshold + 0.05, 2))
                reason = f"ema_low:{ema_rate:.3f}"

            if new_threshold != threshold:
                threshold = new_threshold
                conn.execute(
                    """
                    INSERT INTO policy_history (category, threshold, reason, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (category, threshold, reason, now),
                )

        conn.execute(
            """
            UPDATE policy_stats
            SET total_runs = ?, escalations = ?, dynamic_threshold = ?, updated_at = ?
            WHERE category = ?
            """,
            (total_runs, escalations, threshold, now, category),
        )
        updated = conn.execute(
            "SELECT * FROM policy_stats WHERE category = ?", (category,)
        ).fetchone()
        rated, ok = _feedback_counts(conn, category)
    return _row_to_stats(updated, rated_count=rated, correct_count=ok)


def record_feedback(
    trace_id: str,
    correct: bool,
    note: str | None = None,
    db_path: Path | None = None,
) -> tuple[str, float, float | None]:
    """
    Persist user feedback for a trace, update policy_events.correct, and if a
    fast/moderate answer was marked incorrect, lower its category threshold by 0.05.
    """
    ensure_policy_rows(db_path)
    now = datetime.now(timezone.utc).isoformat()
    correct_int = 1 if correct else 0

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO feedback (trace_id, correct, note, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (trace_id, correct_int, note, now),
        )
        trace_row = conn.execute(
            "SELECT route, query FROM traces WHERE id = ?", (trace_id,)
        ).fetchone()
        event_row = conn.execute(
            "SELECT id, category FROM policy_events WHERE trace_id = ? ORDER BY id DESC LIMIT 1",
            (trace_id,),
        ).fetchone()

        if event_row is not None:
            category = str(event_row["category"])
            conn.execute(
                "UPDATE policy_events SET correct = ? WHERE id = ?",
                (correct_int, int(event_row["id"])),
            )
        else:
            route = str(trace_row["route"]) if trace_row else "fast"
            query = str(trace_row["query"]) if trace_row else ""
            category = classify_query_category(query, route, [])  # type: ignore[arg-type]
            conn.execute(
                """
                INSERT INTO policy_events (category, escalated, correct, trace_id, created_at)
                VALUES (?, 0, ?, ?, ?)
                """,
                (category, correct_int, trace_id, now),
            )

        stats_row = conn.execute(
            "SELECT * FROM policy_stats WHERE category = ?", (category,)
        ).fetchone()
        threshold = float(stats_row["dynamic_threshold"])
        route = str(trace_row["route"]) if trace_row else "fast"

        if not correct and route in {"fast", "moderate"}:
            new_threshold = max(0.45, round(threshold - 0.05, 2))
            if new_threshold != threshold:
                threshold = new_threshold
                conn.execute(
                    """
                    UPDATE policy_stats
                    SET dynamic_threshold = ?, updated_at = ?
                    WHERE category = ?
                    """,
                    (threshold, now, category),
                )
                conn.execute(
                    """
                    INSERT INTO policy_history (category, threshold, reason, created_at)
                    VALUES (?, ?, 'feedback', ?)
                    """,
                    (category, threshold, now),
                )

        rated, ok = _feedback_counts(conn, category)
        user_acc = round(ok / rated, 4) if rated > 0 else None
    return category, threshold, user_acc


def get_policy_history(
    category: str | None = None, db_path: Path | None = None
) -> list[PolicyHistoryEntry]:
    """Return chronological threshold adaptation history, optionally filtered by category."""
    with db_session(db_path) as conn:
        if category:
            rows = conn.execute(
                """
                SELECT id, category, threshold, reason, created_at
                FROM policy_history
                WHERE category = ?
                ORDER BY id ASC
                """,
                (category,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, category, threshold, reason, created_at
                FROM policy_history
                ORDER BY id ASC
                """
            ).fetchall()
    return [
        PolicyHistoryEntry(
            id=int(r["id"]),
            category=r["category"],
            threshold=float(r["threshold"]),
            reason=r["reason"],
            created_at=r["created_at"],
        )
        for r in rows
    ]


def reset_policies(db_path: Path | None = None) -> list[PolicyCategoryStats]:
    """Reset all learned category stats, events, history, and thresholds back to defaults."""
    now = datetime.now(timezone.utc).isoformat()
    default_thresh = settings.confidence_threshold
    ensure_policy_rows(db_path)
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM policy_events")
        conn.execute("DELETE FROM policy_history")
        conn.execute("DELETE FROM feedback")
        conn.execute(
            """
            UPDATE policy_stats
            SET total_runs = 0, escalations = 0, dynamic_threshold = ?, updated_at = ?
            """,
            (default_thresh, now),
        )
    return get_all_policies(db_path)
