"""Pydantic v2 schemas for NeuroRoute API, pipeline state, and telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

Tier = Literal["fast", "moderate", "complex"]
RiskLevel = Literal["low", "medium", "high"]
ExecutionMode = Literal["live", "simulated"]
NodeStatus = Literal["pending", "running", "completed", "skipped", "escalated"]


class InferRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    budget_accuracy_balance: float = Field(default=0.5, ge=0.0, le=1.0)
    force_simulation: bool = False
    preset_id: str | None = None


class ComplexityEstimation(BaseModel):
    complexity_score: float = Field(..., ge=0.0, le=1.0)
    risk_level: RiskLevel
    allocated_budget_tier: Tier
    reasoning: str
    signals: list[str] = Field(default_factory=list)


class EscalationEvent(BaseModel):
    from_tier: Tier
    to_tier: Tier
    initial_confidence: float = Field(..., ge=0.0, le=1.0)
    threshold: float = Field(..., ge=0.0, le=1.0)
    reason: str


class ExecutionNode(BaseModel):
    id: str
    label: str
    tier: str
    status: NodeStatus = "completed"
    latency_ms: float = 0.0
    tokens: int = 0
    cost_usd: float = 0.0
    detail: str = ""


class RagChunk(BaseModel):
    doc_id: str
    title: str
    score: float
    snippet: str


class ToolExecution(BaseModel):
    tool: str
    code: str
    output: str
    success: bool


class VerifierVerdict(BaseModel):
    passed: bool
    notes: str


class ExecutionArtifacts(BaseModel):
    rag_chunks: list[RagChunk] = Field(default_factory=list)
    tool_executions: list[ToolExecution] = Field(default_factory=list)
    verifier_verdict: VerifierVerdict | None = None


class InferenceMetrics(BaseModel):
    total_latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    fixed_heavy_baseline_latency_ms: float
    fixed_heavy_baseline_cost_usd: float
    latency_saved_ms: float
    latency_saved_pct: float
    cost_saved_usd: float
    cost_saved_pct: float


class InferenceResponse(BaseModel):
    trace_id: str = Field(default_factory=lambda: str(uuid4()))
    query: str
    execution_mode: ExecutionMode
    fallback_reason: str | None = None
    estimation: ComplexityEstimation
    initial_tier: Tier
    final_tier: Tier
    escalated: bool = False
    escalations: list[EscalationEvent] = Field(default_factory=list)
    nodes_executed: list[ExecutionNode] = Field(default_factory=list)
    answer: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    artifacts: ExecutionArtifacts = Field(default_factory=ExecutionArtifacts)
    metrics: InferenceMetrics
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


class StreamEvent(BaseModel):
    type: Literal[
        "node_started",
        "node_completed",
        "escalation_triggered",
        "final_result",
    ]
    payload: dict[str, Any]
