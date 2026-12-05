"""Trainable multinomial LogisticRegression router over historical SQLite traces."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from config import BASE_DIR
from database import db_session
from estimator import _DOMAIN_DOC_KEYWORDS
from llm_client import llm_client
from policy import _AMBIGUITY_MARKERS
from rag import rag_retriever
from sandbox import extract_math_expression
from schemas import RoutePath

ROUTER_LABELS: tuple[RoutePath, ...] = ("fast", "moderate", "high_risk")
DEFAULT_MODEL_PATH = BASE_DIR / "data" / "router.pkl"

_cached_bundle: dict[str, Any] | None = None
_cached_mtime: float | None = None
_cached_path: Path | None = None


def extract_router_features(query: str) -> np.ndarray:
    """Build feature vector: 256-d embedding + [word_count, has_math, has_domain_kw, top_rag_score, has_ambiguity]."""
    emb = llm_client.embed_text(query, force_simulation=True)
    lower = query.lower()
    word_count = float(len(query.split()))
    has_math = 1.0 if extract_math_expression(query) is not None else 0.0
    has_domain_kw = (
        1.0 if any(kw in lower for kw in _DOMAIN_DOC_KEYWORDS) else 0.0
    )
    top_chunks = rag_retriever.retrieve(query, top_k=1)
    top_rag_score = float(top_chunks[0].score) if top_chunks else 0.0
    has_ambiguity = 1.0 if any(m in lower for m in _AMBIGUITY_MARKERS) else 0.0

    struct = np.array(
        [word_count, has_math, has_domain_kw, top_rag_score, has_ambiguity],
        dtype=np.float32,
    )
    return np.concatenate([emb, struct])


def train_router(
    db_path: Path | None = None, model_path: Path | None = None
) -> dict[str, Any]:
    """Train multinomial LogisticRegression on verified non-cache traces and persist to router.pkl."""
    target_path = model_path or DEFAULT_MODEL_PATH
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT query, route
            FROM traces
            WHERE cache_hit = 0 AND verified != 0
            ORDER BY rowid ASC
            """
        ).fetchall()

    valid_rows = [r for r in rows if r["route"] in ROUTER_LABELS]
    samples = len(valid_rows)
    if samples < 6 or len({r["route"] for r in valid_rows}) < 2:
        return {
            "trained": False,
            "samples": samples,
            "accuracy_cv": 0.0,
            "confusion_matrix": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "labels": list(ROUTER_LABELS),
            "version": "untrained",
            "trained_at": None,
        }

    X = np.vstack([extract_router_features(r["query"]) for r in valid_rows])
    y = np.array([r["route"] for r in valid_rows])

    class_counts = [int(np.sum(y == lbl)) for lbl in ROUTER_LABELS if np.sum(y == lbl) > 0]
    min_class = min(class_counts)
    n_splits = min(5, min_class)

    clf = LogisticRegression(max_iter=500)
    if n_splits >= 2:
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        preds = cross_val_predict(clf, X, y, cv=cv)
        accuracy_cv = round(float(accuracy_score(y, preds)), 4)
        cm = confusion_matrix(y, preds, labels=list(ROUTER_LABELS)).tolist()
    else:
        clf.fit(X, y)
        preds = clf.predict(X)
        accuracy_cv = round(float(accuracy_score(y, preds)), 4)
        cm = confusion_matrix(y, preds, labels=list(ROUTER_LABELS)).tolist()

    clf.fit(X, y)
    now_iso = datetime.now(timezone.utc).isoformat()
    version = f"v{samples}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    bundle = {
        "model": clf,
        "trained": True,
        "samples": samples,
        "accuracy_cv": accuracy_cv,
        "confusion_matrix": cm,
        "labels": list(ROUTER_LABELS),
        "version": version,
        "trained_at": now_iso,
    }
    target_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, target_path)

    global _cached_bundle, _cached_mtime, _cached_path
    _cached_bundle = bundle
    _cached_mtime = target_path.stat().st_mtime
    _cached_path = target_path

    return {
        "trained": True,
        "samples": samples,
        "accuracy_cv": accuracy_cv,
        "confusion_matrix": cm,
        "labels": list(ROUTER_LABELS),
        "version": version,
        "trained_at": now_iso,
    }


def _load_bundle(model_path: Path | None = None) -> dict[str, Any] | None:
    global _cached_bundle, _cached_mtime, _cached_path
    target_path = model_path or DEFAULT_MODEL_PATH
    if not target_path.exists():
        return None
    mtime = target_path.stat().st_mtime
    if (
        _cached_bundle is not None
        and _cached_path == target_path
        and _cached_mtime == mtime
    ):
        return _cached_bundle
    bundle = joblib.load(target_path)
    _cached_bundle = bundle
    _cached_mtime = mtime
    _cached_path = target_path
    return bundle


def get_router_status(model_path: Path | None = None) -> dict[str, Any]:
    """Return current trained router metadata and confusion matrix."""
    bundle = _load_bundle(model_path)
    if bundle is None:
        return {
            "trained": False,
            "samples": 0,
            "accuracy_cv": 0.0,
            "confusion_matrix": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "labels": list(ROUTER_LABELS),
            "version": "none",
            "trained_at": None,
        }
    return {
        "trained": True,
        "samples": int(bundle["samples"]),
        "accuracy_cv": float(bundle["accuracy_cv"]),
        "confusion_matrix": bundle["confusion_matrix"],
        "labels": bundle.get("labels", list(ROUTER_LABELS)),
        "version": str(bundle["version"]),
        "trained_at": bundle.get("trained_at"),
    }


def predict_route(
    query: str,
    model_path: Path | None = None,
    min_samples: int = 50,
    min_prob: float = 0.7,
) -> tuple[RoutePath, float] | None:
    """Predict pathway if a trained model (>= 50 samples) is confident (>= 0.7)."""
    bundle = _load_bundle(model_path)
    if bundle is None or int(bundle.get("samples", 0)) < min_samples:
        return None
    clf: LogisticRegression = bundle["model"]
    features = extract_router_features(query).reshape(1, -1)
    probs = clf.predict_proba(features)[0]
    best_idx = int(np.argmax(probs))
    best_prob = float(probs[best_idx])
    if best_prob < min_prob:
        return None
    return clf.classes_[best_idx], round(best_prob, 3)
