"""NeuroRoute FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Body, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from benchmark import run_benchmark_suite
from config import settings
from database import (
    check_db_ready,
    get_telemetry,
    init_db,
    save_benchmark_run,
    save_trace,
)
from policy import reset_policies
from router import run_inference
from schemas import (
    BenchmarkRequest,
    BenchmarkResponse,
    HealthResponse,
    InferRequest,
    InferResponse,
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
def health_check() -> HealthResponse:
    """Return service health, Gemini configuration status, DB readiness, and RAG doc count."""
    docs_count = (
        len(list(settings.docs_dir.glob("*.md")))
        if settings.docs_dir.exists()
        else 0
    )
    mode = "live" if settings.gemini_configured else "simulated"
    return HealthResponse(
        status="ok",
        mode=mode,
        gemini_configured=settings.gemini_configured,
        default_mode=mode,
        db_ready=check_db_ready(),
        knowledge_docs_count=docs_count,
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


@app.post("/api/benchmark", response_model=BenchmarkResponse, tags=["benchmark"])
def benchmark(
    request: BenchmarkRequest | None = Body(default=None),
) -> BenchmarkResponse:
    """Run the 15-query mixed benchmark suite comparing Fixed Heavy vs. NeuroRoute."""
    result = run_benchmark_suite(request)
    save_benchmark_run(result)
    return result
