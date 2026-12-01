"""Pydantic v2 schemas for NeuroRoute API, pipeline state, and telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

RoutePath = Literal["fast", "moderate", "high_risk"]
ComplexityLabel = Literal["low", "medium", "high"]
ExecutionMode = Literal["live", "simulated"]


class InferRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    budget_preference: float = Field(default=0.5, ge=0.0, le=1.0)
    force_simulation: bool = False


class StepTrace(BaseModel):
    step_id: str
    name: str
    node_type: str
    tier: str
    status: Literal["completed", "escalated", "skipped"] = "completed"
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


class BaselineComparison(BaseModel):
    fixed_heavy_pipeline: str = "complex + verifier"
    fixed_heavy_latency_ms: float
    fixed_heavy_cost_usd: float
    latency_saved_ms: float
    latency_saved_pct: float
    cost_saved_usd: float
    cost_saved_pct: float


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
    complexity: ComplexitySummary
    confidence: float = Field(..., ge=0.0, le=1.0)
    escalated: bool = False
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
    baseline_comparison: BaselineComparison
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    mode: ExecutionMode
    gemini_configured: bool
    default_mode: ExecutionMode
    db_ready: bool
    knowledge_docs_count: int
    version: str = "0.1.0"
