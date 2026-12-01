"""15-query mixed benchmark suite comparing Fixed Heavy Pipeline vs. NeuroRoute."""

from __future__ import annotations

from dataclasses import dataclass

from router import run_inference
from schemas import (
    BenchmarkCategory,
    BenchmarkQueryResult,
    BenchmarkRequest,
    BenchmarkResponse,
    ExecutionMode,
    InferRequest,
)


@dataclass(frozen=True)
class BenchmarkCase:
    query: str
    category: BenchmarkCategory
    budget_preference: float = 0.5


BENCHMARK_SUITE: tuple[BenchmarkCase, ...] = (
    # Easy queries (5) -> Fast Path
    BenchmarkCase("What is the capital of France?", "easy", 0.5),
    BenchmarkCase("Define HTTP 429 status code in one sentence.", "easy", 0.5),
    BenchmarkCase("Convert 100 Celsius to Fahrenheit.", "easy", 0.5),
    BenchmarkCase("What does JSON stand for?", "easy", 0.5),
    BenchmarkCase("List three primary colors.", "easy", 0.5),
    # RAG / Policy queries (4) -> Moderate Path
    BenchmarkCase(
        "What is our company refund window and restocking policy?",
        "rag",
        0.5,
    ),
    BenchmarkCase(
        "Summarize the PTO annual leave carryover limit from our policy.",
        "rag",
        0.5,
    ),
    BenchmarkCase(
        "What are our API rate limits and retry policy guidelines?",
        "rag",
        0.5,
    ),
    BenchmarkCase(
        "What steps are in the production deployment checklist?",
        "rag",
        0.5,
    ),
    # Math / High-Risk queries (4) -> High-Risk Path (Tool + Verifier)
    BenchmarkCase(
        "Calculate 15% of 2400 and verify the financial compliance impact.",
        "high_risk",
        0.5,
    ),
    BenchmarkCase(
        "Compute (12500 * 0.18) + 450 and audit the tax liability.",
        "high_risk",
        0.5,
    ),
    BenchmarkCase(
        "Calculate compound interest on 10000 * (1 + 0.08) ** 5 and verify risk.",
        "high_risk",
        0.5,
    ),
    BenchmarkCase(
        "Evaluate sqrt(144) * 25 + 150 and verify the incident SLA budget.",
        "high_risk",
        0.5,
    ),
    # Escalation cases (2) -> Initial Fast Path escalating due to low confidence
    BenchmarkCase(
        "Maybe it is unclear whether this edge case should escalate?",
        "escalation",
        0.0,
    ),
    BenchmarkCase(
        "Not sure if this ambiguous billing rule depends on hidden terms?",
        "escalation",
        0.0,
    ),
)


def run_benchmark_suite(
    request: BenchmarkRequest | None = None,
) -> BenchmarkResponse:
    """Execute the 15-query mixed benchmark suite and compute aggregate savings."""
    req = request or BenchmarkRequest()
    results: list[BenchmarkQueryResult] = []
    route_breakdown: dict[str, int] = {"fast": 0, "moderate": 0, "high_risk": 0}

    total_neuro_latency = 0.0
    total_fixed_latency = 0.0
    total_neuro_cost = 0.0
    total_fixed_cost = 0.0
    escalated_count = 0
    execution_mode: ExecutionMode = "simulated"

    for case in BENCHMARK_SUITE:
        # Use case-specific budget_preference for escalation cases if default 0.5 was passed,
        # otherwise respect explicit caller override if they customized it.
        budget_pref = (
            case.budget_preference
            if req.budget_preference == 0.5
            else req.budget_preference
        )
        infer_res = run_inference(
            InferRequest(
                query=case.query,
                budget_preference=budget_pref,
                force_simulation=req.force_simulation,
            ),
            simulate_delay=False,
        )
        execution_mode = infer_res.execution_mode

        route_breakdown[infer_res.route] = route_breakdown.get(infer_res.route, 0) + 1
        if infer_res.escalated:
            escalated_count += 1

        baseline = infer_res.baseline_comparison
        total_neuro_latency += infer_res.total_latency_ms
        total_fixed_latency += baseline.fixed_heavy_latency_ms
        total_neuro_cost += infer_res.total_cost_usd
        total_fixed_cost += baseline.fixed_heavy_cost_usd

        results.append(
            BenchmarkQueryResult(
                query=case.query,
                category=case.category,
                initial_route=infer_res.initial_route,
                route=infer_res.route,
                complexity=infer_res.complexity.complexity_score,
                confidence=infer_res.confidence,
                escalated=infer_res.escalated,
                neuroroute_latency_ms=infer_res.total_latency_ms,
                fixed_heavy_latency_ms=baseline.fixed_heavy_latency_ms,
                latency_saved_pct=baseline.latency_saved_pct,
                neuroroute_cost_usd=infer_res.total_cost_usd,
                fixed_heavy_cost_usd=baseline.fixed_heavy_cost_usd,
                cost_saved_pct=baseline.cost_saved_pct,
                tokens_used=infer_res.tokens_used,
            )
        )

    total_queries = len(results)
    neuroroute_avg_latency_ms = round(total_neuro_latency / total_queries, 2)
    fixed_avg_latency_ms = round(total_fixed_latency / total_queries, 2)
    latency_saved_pct = (
        round(
            ((total_fixed_latency - total_neuro_latency) / total_fixed_latency) * 100.0,
            2,
        )
        if total_fixed_latency > 0
        else 0.0
    )
    cost_saved_pct = (
        round(
            ((total_fixed_cost - total_neuro_cost) / total_fixed_cost) * 100.0,
            2,
        )
        if total_fixed_cost > 0
        else 0.0
    )
    escalation_rate = round((escalated_count / total_queries) * 100.0, 2)

    return BenchmarkResponse(
        execution_mode=execution_mode,
        total_queries=total_queries,
        neuroroute_avg_latency_ms=neuroroute_avg_latency_ms,
        fixed_avg_latency_ms=fixed_avg_latency_ms,
        latency_saved_pct=latency_saved_pct,
        neuroroute_total_cost_usd=round(total_neuro_cost, 8),
        fixed_total_cost_usd=round(total_fixed_cost, 8),
        cost_saved_pct=cost_saved_pct,
        escalation_rate=escalation_rate,
        route_breakdown=route_breakdown,
        results=results,
    )
