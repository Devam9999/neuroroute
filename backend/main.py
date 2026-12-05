"""NeuroRoute FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from benchmark import run_benchmark_suite
from config import settings
from database import (
    check_db_ready,
    clear_query_cache,
    get_telemetry,
    init_db,
    save_benchmark_run,
    save_trace,
)
import llm_client as llm_client_mod
from policy import get_policy_history, reset_policies
from router import run_inference
from schemas import (
    BenchmarkRequest,
    BenchmarkResponse,
    HealthMode,
    HealthResponse,
    InferRequest,
    InferResponse,
    PolicyHistoryResponse,
    PolicyResetResponse,
    TelemetryResponse,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="NeuroRoute API",
    description="Self-Optimizing AI Inference Architecture (SNH-AI-02)",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health_check(probe: bool = False) -> HealthResponse:
    """Return service health, live/degraded/simulated mode, DB readiness, and RAG doc count."""
    docs_count = (
        len(list(settings.docs_dir.glob("*.md")))
        if settings.docs_dir.exists()
        else 0
    )
    gemini_configured = llm_client_mod.settings.gemini_configured
    if probe and gemini_configured:
        llm_client_mod.llm_client.generate(
            prompt="Reply OK",
            tier="fast",
            force_simulation=False,
            simulate_delay=False,
        )

    live_health = llm_client_mod.get_live_health()
    if not gemini_configured:
        mode: HealthMode = "simulated"
        default_mode = "simulated"
    elif live_health["last_live_error"] is not None:
        mode = "degraded"
        default_mode = "live"
    else:
        mode = "live"
        default_mode = "live"

    return HealthResponse(
        status="ok",
        mode=mode,
        gemini_configured=gemini_configured,
        default_mode=default_mode,  # type: ignore[arg-type]
        db_ready=check_db_ready(),
        knowledge_docs_count=docs_count,
        last_live_success_at=live_health["last_live_success_at"],
        last_live_error=live_health["last_live_error"],
        live_calls=live_health["live_calls"],
        live_failures=live_health["live_failures"],
    )


@app.post("/api/infer", response_model=InferResponse, tags=["inference"])
def infer(request: InferRequest) -> InferResponse:
    """Run adaptive NeuroRoute inference with dynamic routing and confidence escalation."""
    result = run_inference(request)
    save_trace(result)
    return result


@app.get("/api/telemetry", response_model=TelemetryResponse, tags=["telemetry"])
def telemetry() -> TelemetryResponse:
    """Return aggregate KPIs and the 25 most recent persisted inference traces."""
    return get_telemetry()


@app.post("/api/policy/reset", response_model=PolicyResetResponse, tags=["policy"])
def policy_reset() -> PolicyResetResponse:
    """Reset learned per-category policy thresholds and escalation stats for live demos."""
    return PolicyResetResponse(policies=reset_policies())


@app.get("/api/policy/history", response_model=PolicyHistoryResponse, tags=["policy"])
def policy_history(category: str | None = None) -> PolicyHistoryResponse:
    """Return threshold adaptation history entries, optionally filtered by category."""
    return PolicyHistoryResponse(history=get_policy_history(category=category))


@app.delete("/api/cache", tags=["cache"])
def clear_cache(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> dict[str, object]:
    """Clear all entries from query_cache (admin-protected when ADMIN_API_KEY is set)."""
    if settings.admin_api_key and x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Key")
    cleared = clear_query_cache()
    return {"status": "ok", "cleared": cleared}


@app.post("/api/benchmark", response_model=BenchmarkResponse, tags=["benchmark"])
def benchmark(
    request: BenchmarkRequest | None = Body(default=None),
) -> BenchmarkResponse:
    """Run the 15-query mixed benchmark suite comparing Fixed Heavy vs. NeuroRoute."""
    result = run_benchmark_suite(request)
    save_benchmark_run(result)
    return result
