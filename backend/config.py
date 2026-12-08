"""Centralized application configuration loaded from .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_db_path(raw: str) -> Path:
    path = Path(raw)
    if path.is_absolute() or raw.startswith("/"):
        return path
    return BASE_DIR / path


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for the NeuroRoute backend."""

    base_dir: Path = BASE_DIR
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    force_simulation: bool = _parse_bool(os.getenv("FORCE_SIMULATION"), default=False)
    db_path: Path = _resolve_db_path(os.getenv("DB_PATH", "data/neuroroute.db"))
    docs_dir: Path = BASE_DIR / os.getenv("DOCS_DIR", "data/docs")
    confidence_threshold: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.75"))
    confidence_method: str = os.getenv("CONFIDENCE_METHOD", "live_rule").strip().lower()
    rag_route_min_score: float = float(os.getenv("RAG_ROUTE_MIN_SCORE", "0.30"))
    rag_min_cite_score: float = float(os.getenv("RAG_MIN_CITE_SCORE", "0.25"))
    policy_window: int = int(os.getenv("POLICY_WINDOW", "20"))
    cache_ttl_s: int = int(os.getenv("CACHE_TTL_S", "86400"))
    # Bump CACHE_VERSION whenever routing, confidence or answer logic changes.
    cache_version: str = os.getenv("CACHE_VERSION", "2026-12-08-1").strip()
    admin_api_key: str = os.getenv("ADMIN_API_KEY", "").strip()
    infer_rate: str = os.getenv("INFER_RATE", "30/minute").strip()
    llm_timeout_s: float = float(os.getenv("LLM_TIMEOUT_S", "20.0"))
    model_fast: str = os.getenv("MODEL_FAST", "gemini-3.5-flash-lite").strip()
    model_moderate: str = os.getenv("MODEL_MODERATE", "gemini-3.5-flash").strip()
    model_complex: str = os.getenv("MODEL_COMPLEX", "gemini-3.5-flash").strip()
    model_verifier: str = os.getenv("MODEL_VERIFIER", "gemini-3.5-flash-lite").strip()
    semantic_cache_min_sim: float = float(
        os.getenv("SEMANTIC_CACHE_MIN_SIM", "0.92")
    )
    router_retrain_every: int = int(os.getenv("ROUTER_RETRAIN_EVERY", "100"))
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,https://neuroroute-virid.vercel.app,https://neuroroute-9645.vercel.app",
        ).split(",")
        if origin.strip()
    )

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key) and not self.force_simulation


settings = Settings()
