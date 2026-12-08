"""Pydantic v2 schemas for NeuroRoute API, pipeline state, and telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

RoutePath = Literal["fast", "moderate", "high_risk"]
ComplexityLabel = Literal["low", "medium", "high"]
ExecutionMode = Literal["live", "simulated", "mixed"]
AnswerSource = Literal["live_model", "built_in_engine"]
VerifierMode = Literal["live", "failed", "not_run", "skipped_offline"]
AnswerCompleteness = Literal["complete", "partial"]
HealthMode = Literal["live", "degraded", "simulated"]


class ChatMessage(BaseModel):
    role: str
    content: str


class InferRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    budget_preference: float = Field(default=0.5, ge=0.0, le=1.0)
    force_simulation: bool = False
    hallucination_check: bool = True
    max_cost_usd: float | None = Field(default=None, gt=0.0)
    max_latency_ms: float | None = Field(default=None, gt=0.0)
    session_id: str | None = None
    history: list[ChatMessage] | None = None
    response_schema: dict[str, Any] | None = None


class StepTrace(BaseModel):
    step_id: str
    name: str
    node_type: str
    tier: str
    status: Literal["completed", "escalated", "skipped", "failed", "capped"] = "completed"
    latency_ms: float = 0.0
    tokens_used: int = 0
    cost_usd: float = 0.0
    timestamp_ms: float = 0.0
    detail: str = ""


class RagSource(BaseModel):
    doc_id: str
    title: str
    score: float
    snippet: str


class ToolOutput(BaseModel):
    tool: str
    expression: str
    result: Any = None
    success: bool
    error: str | None = None
    source: Literal["extracted", "translated"] | None = None


class BaselineComparison(BaseModel):
    fixed_heavy_pipeline: str = "complex + verifier"
    fixed_heavy_latency_ms: float
    fixed_heavy_cost_usd: float
    latency_saved_ms: float
    latency_saved_pct: float
    cost_saved_usd: float
    cost_saved_pct: float
    basis: Literal["measured", "estimated"] = "estimated"
    baseline_sample_count: int | None = None


class ComplexitySummary(BaseModel):
    complexity_score: float = Field(..., ge=0.0, le=1.0)
    risk_score: float = Field(..., ge=0.0, le=1.0)
    complexity_level: ComplexityLabel
    pathway: RoutePath
    allocated_budget: str
    reasoning: str
    signals: list[str] = Field(default_factory=list)


class InferResponse(BaseModel):
    trace_id: str = Field(default_factory=lambda: str(uuid4()))
    query: str
    execution_mode: ExecutionMode
    fallback_reason: str | None = None
    answer: str
    route: RoutePath
    initial_route: RoutePath
    route_path: list[str] = Field(default_factory=list)
    complexity: ComplexitySummary
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_method: str = "heuristic"
    escalated: bool = False
    budget_capped: bool = False
    escalation_reason: str | None = None
    total_latency_ms: float
    total_cost_usd: float
    tokens_used: int
    prompt_tokens: int
    completion_tokens: int
    steps: list[StepTrace] = Field(default_factory=list)
    rag_sources: list[RagSource] = Field(default_factory=list)
    tool_outputs: list[ToolOutput] = Field(default_factory=list)
    verifier_verdict: str | None = None
    verified: bool = False
    verifier_mode: VerifierMode = "not_run"
    answer_source: AnswerSource = "built_in_engine"
    answer_model: str | None = None
    fallback_steps: list[str] = Field(default_factory=list)
    answer_completeness: AnswerCompleteness = "complete"
    offline_source: str | None = None
    story: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    cache_type: Literal["exact", "semantic"] | None = None
    cache_similarity: float | None = None
    cached_query: str | None = None
    policy_category: str | None = None
    promoted_by_policy: bool = False
    active_threshold: float = 0.75
    baseline_comparison: BaselineComparison
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class DocInfo(BaseModel):
    filename: str
    size_bytes: int
    char_count: int
    chunk_count: int


class DocsListResponse(BaseModel):
    docs: list[DocInfo] = Field(default_factory=list)


class DocUploadResponse(BaseModel):
    status: Literal["ok"] = "ok"
    doc: DocInfo
    total_docs: int


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    mode: HealthMode
    gemini_configured: bool
    default_mode: ExecutionMode
    db_ready: bool
    knowledge_docs_count: int
    last_live_success_at: str | None = None
    last_live_error: str | None = None
    live_calls: int = 0
    live_failures: int = 0
    model_probes: dict[str, str] | None = None
    tiers_identical: bool = False
    model_display_names: dict[str, str] = Field(default_factory=dict)
    version: str = "0.1.0"


class TraceRecord(BaseModel):
    id: str
    timestamp: str
    query: str
    route: RoutePath
    complexity: float
    confidence: float
    escalated: bool
    total_latency_ms: float
    total_cost_usd: float
    tokens_used: int
    cache_hit: bool = False
    steps: list[StepTrace] = Field(default_factory=list)
    baseline_comparison: BaselineComparison


class PolicyCategoryStats(BaseModel):
    category: Literal["simple", "rag_policy", "math_logic", "ambiguous"]
    total_runs: int
    escalations: int
    escalation_rate: float
    dynamic_threshold: float
    rated_count: int = 0
    correct_count: int = 0
    user_accuracy: float | None = None
    updated_at: str


class FeedbackRequest(BaseModel):
    trace_id: str = Field(..., min_length=1)
    correct: bool
    note: str | None = Field(default=None, max_length=500)


class FeedbackResponse(BaseModel):
    status: Literal["ok"] = "ok"
    trace_id: str
    category: str
    correct: bool
    new_threshold: float
    user_accuracy: float | None = None


class PolicyResetResponse(BaseModel):
    status: Literal["ok"] = "ok"
    policies: list[PolicyCategoryStats]


class PolicyHistoryEntry(BaseModel):
    id: int
    category: Literal["simple", "rag_policy", "math_logic", "ambiguous"]
    threshold: float
    reason: str
    created_at: str


class PolicyHistoryResponse(BaseModel):
    history: list[PolicyHistoryEntry] = Field(default_factory=list)


class RouterStatusResponse(BaseModel):
    trained: bool
    samples: int
    accuracy_cv: float
    confusion_matrix: list[list[int]]
    labels: list[str] = Field(default_factory=lambda: ["fast", "moderate", "high_risk"])
    version: str
    trained_at: str | None = None


class LatestBenchmark(BaseModel):
    run_at: str
    total_queries: int
    accuracy_pct: float
    route_breakdown: dict[str, int]
    neuroroute_total_cost_usd: float
    fixed_total_cost_usd: float
    neuroroute_avg_latency_ms: float
    fixed_avg_latency_ms: float
    cost_saved_pct: float
    latency_saved_pct: float
    escalation_rate: float


class TelemetryResponse(BaseModel):
    total_requests: int
    cache_hits: int = 0
    avg_latency_ms: float
    total_cost_usd: float
    baseline_cost_usd: float
    cost_saved_pct: float
    latency_saved_pct: float
    escalation_rate: float
    route_breakdown: dict[str, int]
    learned_policies: list[PolicyCategoryStats] = Field(default_factory=list)
    recent_traces: list[TraceRecord] = Field(default_factory=list)
    latest_benchmark: LatestBenchmark | None = None
    benchmark_size: int = 0
    benchmark_categories: dict[str, int] = Field(default_factory=dict)


BenchmarkCategory = Literal["easy", "rag", "high_risk", "escalation"]


class BenchmarkRequest(BaseModel):
    force_simulation: bool = False
    budget_preference: float = Field(default=0.5, ge=0.0, le=1.0)
    mode: Literal["modeled", "measured"] = "modeled"


class BenchmarkQueryResult(BaseModel):
    query: str
    category: BenchmarkCategory
    initial_route: RoutePath
    route: RoutePath
    complexity: float
    confidence: float
    escalated: bool
    neuroroute_latency_ms: float
    fixed_heavy_latency_ms: float
    latency_saved_pct: float
    neuroroute_cost_usd: float
    fixed_heavy_cost_usd: float
    cost_saved_pct: float
    tokens_used: int
    passed: bool = True
    check_detail: str = ""
    heavy_answer: str | None = None


class BenchmarkResponse(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    execution_mode: ExecutionMode
    measured: bool = False
    answer_agreement_pct: float | None = None
    total_queries: int
    accuracy_pct: float = 100.0
    neuroroute_avg_latency_ms: float
    fixed_avg_latency_ms: float
    latency_saved_pct: float
    neuroroute_total_cost_usd: float
    fixed_total_cost_usd: float
    cost_saved_pct: float
    escalation_rate: float
    route_breakdown: dict[str, int]
    results: list[BenchmarkQueryResult] = Field(default_factory=list)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class DocInfo(BaseModel):
    filename: str
    size_bytes: int
    char_count: int
    chunk_count: int


class DocsListResponse(BaseModel):
    docs: list[DocInfo] = Field(default_factory=list)


class DocUploadResponse(BaseModel):
    status: Literal["ok"] = "ok"
    doc: DocInfo
    total_docs: int
