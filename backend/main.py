"""NeuroRoute FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
import json
from pathlib import Path
import re

from fastapi import (
    BackgroundTasks,
    Body,
    FastAPI,
    File,
    Header,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from benchmark import run_benchmark_suite
import config as config_mod
from config import settings
from database import (
    check_db_ready,
    clear_query_cache,
    count_non_cache_traces,
    get_telemetry,
    get_trace_by_id,
    init_db,
    save_benchmark_run,
    save_trace,
)
from learned_router import get_router_status, train_router
import llm_client as llm_client_mod
from policy import get_policy_history, record_feedback, reset_policies
from rag import rag_retriever
from router import iter_inference, run_inference
from schemas import (
    BenchmarkRequest,
    BenchmarkResponse,
    DocInfo,
    DocsListResponse,
    DocUploadResponse,
    FeedbackRequest,
    FeedbackResponse,
    HealthMode,
    HealthResponse,
    InferRequest,
    InferResponse,
    PolicyHistoryResponse,
    PolicyResetResponse,
    RouterStatusResponse,
    TelemetryResponse,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def _client_ip(request: Request) -> str:
    xff = request.headers.get("X-Forwarded-For", "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return get_remote_address(request)


def _require_admin(x_admin_key: str | None) -> None:
    active_key = config_mod.settings.admin_api_key
    if active_key and x_admin_key != active_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Key")


limiter = Limiter(key_func=_client_ip)

app = FastAPI(
    title="NeuroRoute API",
    description="Self-Optimizing AI Inference Architecture (SNH-AI-02)",
    version="0.1.0",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(
        {
            *settings.cors_origins,
            "http://localhost:3000",
            "https://neuroroute-virid.vercel.app",
            "https://neuroroute-9645.vercel.app",
        }
    ),
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["system"])
@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health_check(probe: bool = False) -> HealthResponse:
    """Return service health, live/degraded/simulated mode, DB readiness, and RAG doc count."""
    docs_count = len(rag_retriever.list_documents())
    gemini_configured = llm_client_mod.settings.gemini_configured
    model_probes: dict[str, str] | None = None
    if probe and gemini_configured:
        model_probes = llm_client_mod.llm_client.probe_models()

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

    from pricing import get_model_spec

    tiers: tuple[str, ...] = ("fast", "moderate", "complex", "verifier")
    tier_models = {get_model_spec(t).model_id for t in tiers}  # type: ignore[arg-type]
    model_display_names = {
        t: get_model_spec(t).display_name for t in tiers  # type: ignore[arg-type]
    }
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
        model_probes=model_probes,
        tiers_identical=len(tier_models) == 1,
        model_display_names=model_display_names,
    )


@app.post("/api/infer", response_model=InferResponse, tags=["inference"])
@limiter.limit(lambda: config_mod.settings.infer_rate)
def infer(
    request: Request,
    payload: InferRequest,
    background_tasks: BackgroundTasks,
) -> InferResponse:
    """Run adaptive NeuroRoute inference with dynamic routing and confidence escalation."""
    result = run_inference(payload)
    save_trace(result)
    if not result.cache_hit:
        total_non_cache = count_non_cache_traces()
        every = max(1, config_mod.settings.router_retrain_every)
        if total_non_cache > 0 and total_non_cache % every == 0:
            background_tasks.add_task(train_router)
    return result


@app.post("/api/infer/stream", tags=["inference"])
@limiter.limit(lambda: config_mod.settings.infer_rate)
def infer_stream(
    request: Request,
    payload: InferRequest,
    background_tasks: BackgroundTasks,
) -> StreamingResponse:
    """Stream step, token, and final result events as Server-Sent Events (SSE)."""

    def _event_stream():
        for event_type, item in iter_inference(payload):
            if event_type == "step":
                yield f"event: step\ndata: {item.model_dump_json()}\n\n"
            elif event_type == "token":
                yield f"event: token\ndata: {json.dumps({'token': item})}\n\n"
            elif event_type == "result":
                save_trace(item)
                if not item.cache_hit:
                    total_non_cache = count_non_cache_traces()
                    every = max(1, config_mod.settings.router_retrain_every)
                    if total_non_cache > 0 and total_non_cache % every == 0:
                        background_tasks.add_task(train_router)
                yield f"event: result\ndata: {item.model_dump_json()}\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/telemetry", response_model=TelemetryResponse, tags=["telemetry"])
def telemetry() -> TelemetryResponse:
    """Return aggregate KPIs and the 25 most recent persisted inference traces."""
    return get_telemetry()


@app.get("/api/traces/{trace_id}", response_model=InferResponse, tags=["telemetry"])
def get_trace(trace_id: str) -> InferResponse:
    """Return the full stored InferResponse for a persisted trace_id."""
    trace = get_trace_by_id(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail="Trace not found")
    return trace


@app.post("/api/policy/reset", response_model=PolicyResetResponse, tags=["policy"])
def policy_reset(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> PolicyResetResponse:
    """Reset learned per-category policy thresholds and escalation stats for live demos."""
    _require_admin(x_admin_key)
    return PolicyResetResponse(policies=reset_policies())


@app.get("/api/policy/history", response_model=PolicyHistoryResponse, tags=["policy"])
def policy_history(category: str | None = None) -> PolicyHistoryResponse:
    """Return threshold adaptation history entries, optionally filtered by category."""
    return PolicyHistoryResponse(history=get_policy_history(category=category))


@app.post("/api/feedback", response_model=FeedbackResponse, tags=["feedback"])
def submit_feedback(payload: FeedbackRequest) -> FeedbackResponse:
    """Record user correctness feedback and adapt policy thresholds on missed escalations."""
    category, new_threshold, user_acc = record_feedback(
        trace_id=payload.trace_id,
        correct=payload.correct,
        note=payload.note,
    )
    return FeedbackResponse(
        trace_id=payload.trace_id,
        category=category,
        correct=payload.correct,
        new_threshold=new_threshold,
        user_accuracy=user_acc,
    )


@app.delete("/api/cache", tags=["cache"])
def clear_cache(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> dict[str, object]:
    """Clear all entries from query_cache (admin-protected when ADMIN_API_KEY is set)."""
    _require_admin(x_admin_key)
    cleared = clear_query_cache()
    return {"status": "ok", "cleared": cleared}


@app.post("/api/router/train", response_model=RouterStatusResponse, tags=["router"])
def router_train(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> RouterStatusResponse:
    """Train the multinomial LogisticRegression router on historical SQLite traces."""
    _require_admin(x_admin_key)
    return RouterStatusResponse(**train_router())


@app.get("/api/router/status", response_model=RouterStatusResponse, tags=["router"])
def router_status() -> RouterStatusResponse:
    """Return learned router status, CV accuracy, and 3x3 confusion matrix."""
    return RouterStatusResponse(**get_router_status())


@app.post("/api/benchmark", response_model=BenchmarkResponse, tags=["benchmark"])
@limiter.limit("2/minute")
def benchmark(
    request: Request,
    payload: BenchmarkRequest | None = Body(default=None),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> BenchmarkResponse:
    """Run the mixed benchmark suite comparing Fixed Heavy vs. NeuroRoute."""
    is_live_mode = llm_client_mod.settings.gemini_configured and not (
        payload and payload.force_simulation
    )
    if is_live_mode:
        _require_admin(x_admin_key)
    result = run_benchmark_suite(payload)
    save_benchmark_run(result)
    return result


@app.get("/api/docs", response_model=DocsListResponse, tags=["docs"])
def list_docs() -> DocsListResponse:
    """List indexed local knowledge base documents."""
    return DocsListResponse(
        docs=[DocInfo(**d) for d in rag_retriever.list_documents()]
    )


@app.post("/api/docs/upload", response_model=DocUploadResponse, tags=["docs"])
async def upload_doc(file: UploadFile = File(...)) -> DocUploadResponse:
    """Upload a .md or .txt document into data/docs/ and reload the TF-IDF index."""
    raw_name = Path(file.filename or "").name
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", raw_name).lstrip(".")
    suffix = Path(safe_name).suffix.lower()
    if not safe_name or suffix not in {".md", ".txt"}:
        raise HTTPException(
            status_code=400, detail="Only .md and .txt files are supported"
        )

    content_bytes = await file.read()
    if not content_bytes or len(content_bytes) > 512 * 1024:
        raise HTTPException(
            status_code=400, detail="File must be non-empty and under 512 KB"
        )
    try:
        text = content_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=400, detail="File must be valid UTF-8 text"
        ) from exc

    docs_root = rag_retriever.docs_dir.resolve()
    docs_root.mkdir(parents=True, exist_ok=True)
    target = (docs_root / safe_name).resolve()
    if target.parent != docs_root:
        raise HTTPException(status_code=400, detail="Invalid filename")

    target.write_text(text, encoding="utf-8")
    rag_retriever.reload()
    docs = rag_retriever.list_documents()
    uploaded = next((d for d in docs if d["filename"] == safe_name), None)
    assert uploaded is not None
    return DocUploadResponse(doc=DocInfo(**uploaded), total_docs=len(docs))
