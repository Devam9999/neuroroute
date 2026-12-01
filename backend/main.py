"""NeuroRoute FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import check_db_ready, init_db
from router import run_inference
from schemas import HealthResponse, InferRequest, InferResponse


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
    return run_inference(request)
