"""Online Self-Optimizing Policy Engine backed by SQLite."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from config import settings
from database import db_session
from schemas import PolicyCategoryStats, RoutePath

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
    if initial_route == "high_risk" or "numeric_computation" in signals:
        return "math_logic"
    if initial_route == "moderate" or any(
        s.startswith("domain_docs:") for s in signals
    ):
        return "rag_policy"
    return "simple"


def _row_to_stats(row) -> PolicyCategoryStats:
    total = int(row["total_runs"])
    esc = int(row["escalations"])
    rate = round(esc / total, 4) if total > 0 else 0.0
    return PolicyCategoryStats(
        category=row["category"],
        total_runs=total,
        escalations=esc,
        escalation_rate=rate,
        dynamic_threshold=float(row["dynamic_threshold"]),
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


def get_category_policy(
    category: PolicyCategory, db_path: Path | None = None
) -> PolicyCategoryStats:
    """Fetch current learned policy stats for a single category."""
    ensure_policy_rows(db_path)
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM policy_stats WHERE category = ?", (category,)
        ).fetchone()
    return _row_to_stats(row)


def get_all_policies(db_path: Path | None = None) -> list[PolicyCategoryStats]:
    """Return learned policy stats for all categories in canonical order."""
    ensure_policy_rows(db_path)
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT * FROM policy_stats").fetchall()
    by_cat = {row["category"]: _row_to_stats(row) for row in rows}
    return [by_cat[cat] for cat in CATEGORIES if cat in by_cat]


def record_policy_outcome(
    category: PolicyCategory, escalated: bool, db_path: Path | None = None
) -> PolicyCategoryStats:
    """
    Update category run/escalation counters and adapt dynamic_threshold:
    If total_runs >= 3 and rolling escalation rate > 0.25, lower dynamic_threshold
    by 0.10 (floored at 0.45) so future queries promote directly without wasting a hop.
    """
    ensure_policy_rows(db_path)
    now = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM policy_stats WHERE category = ?", (category,)
        ).fetchone()
        total_runs = int(row["total_runs"]) + 1
        escalations = int(row["escalations"]) + (1 if escalated else 0)
        threshold = float(row["dynamic_threshold"])

        if total_runs >= 3 and (escalations / total_runs) > 0.25 and escalated:
            threshold = max(0.45, round(threshold - 0.10, 2))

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
    return _row_to_stats(updated)


def reset_policies(db_path: Path | None = None) -> list[PolicyCategoryStats]:
    """Reset all learned category stats and thresholds back to defaults."""
    now = datetime.now(timezone.utc).isoformat()
    default_thresh = settings.confidence_threshold
    ensure_policy_rows(db_path)
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE policy_stats
            SET total_runs = 0, escalations = 0, dynamic_threshold = ?, updated_at = ?
            """,
            (default_thresh, now),
        )
    return get_all_policies(db_path)
