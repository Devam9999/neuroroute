"""Mixed benchmark suite comparing Fixed Heavy Pipeline vs. NeuroRoute."""

from __future__ import annotations

from dataclasses import dataclass

from llm_client import llm_client
from router import run_inference
from schemas import (
    BenchmarkCategory,
    BenchmarkQueryResult,
    BenchmarkRequest,
    BenchmarkResponse,
    ExecutionMode,
    InferRequest,
    InferResponse,
)


@dataclass(frozen=True)
class BenchmarkCase:
    query: str
    category: BenchmarkCategory
    budget_preference: float = 0.5
    expected_doc: str | None = None
    expected_number: float | None = None
    expected_substring: str | None = None


BENCHMARK_SUITE: tuple[BenchmarkCase, ...] = (
    # Easy queries (5) -> Fast Path
    BenchmarkCase(
        "What is the capital of France?", "easy", 0.5, expected_substring="paris"
    ),
    BenchmarkCase("Define HTTP 429 status code in one sentence.", "easy", 0.5),
    BenchmarkCase("Convert 100 Celsius to Fahrenheit.", "easy", 0.5),
    BenchmarkCase("What does JSON stand for?", "easy", 0.5),
    BenchmarkCase("List three primary colors.", "easy", 0.5),
    BenchmarkCase("What is 17 * 23?", "easy", 0.5, expected_number=391.0),
    # RAG / Policy queries (5) -> Moderate Path with expected doc citations
    BenchmarkCase(
        "What is our refund window?",
        "rag",
        0.5,
        expected_doc="refund_rules.md",
    ),
    BenchmarkCase(
        "What is our company refund window and restocking policy?",
        "rag",
        0.5,
        expected_doc="refund_rules.md",
    ),
    BenchmarkCase(
        "Summarize the PTO annual leave carryover limit from our policy.",
        "rag",
        0.5,
        expected_doc="leave_policy.md",
    ),
    BenchmarkCase(
        "What are our API rate limits and retry policy guidelines?",
        "rag",
        0.5,
        expected_doc="api_rate_limits.md",
    ),
    BenchmarkCase(
        "What steps are in the production deployment checklist?",
        "rag",
        0.5,
        expected_doc="deployment_checklist.md",
    ),
    # Math / High-Risk queries (4) -> High-Risk Path (Tool + Verifier)
    BenchmarkCase(
        "Calculate 15% of 2400 and verify the financial compliance impact.",
        "high_risk",
        0.5,
        expected_number=360.0,
    ),
    BenchmarkCase(
        "Compute (12500 * 0.18) + 450 and audit the tax liability.",
        "high_risk",
        0.5,
        expected_number=2700.0,
    ),
    BenchmarkCase(
        "Calculate compound interest on 10000 * (1 + 0.08) ** 5 and verify risk.",
        "high_risk",
        0.5,
        expected_number=14693.280768,
    ),
    BenchmarkCase(
        "Evaluate sqrt(144) * 25 + 150 and verify the incident SLA budget.",
        "high_risk",
        0.5,
        expected_number=450.0,
    ),
    BenchmarkCase(
        "If I invest 5000 at 7% for 3 years compounded annually, what do I get?",
        "high_risk",
        0.5,
        expected_number=6125.215,
    ),
    BenchmarkCase(
        "Calculate the ROI if cost is 200 and revenue is 260",
        "high_risk",
        0.5,
        expected_number=30.0,
    ),
    # Escalation cases (2) -> Initial Fast Path escalating due to low confidence
    BenchmarkCase(
        "If I invest ₹10,000 at 8% a year for 5 years, how much will I have?",
        "high_risk",
        0.5,
        expected_number=14693.280768,
    ),
    BenchmarkCase(
        "What is 18% GST on ₹2,500?",
        "high_risk",
        0.5,
        expected_number=450.0,
    ),
    BenchmarkCase(
        "Can I get a refund if I cancelled after the deadline but the product was faulty?",
        "escalation",
        0.5,
    ),
    BenchmarkCase(
        "Should we roll back the deployment if error rates are rising but the canary looks healthy?",
        "escalation",
        0.5,
    ),
)


def _evaluate_accuracy(case: BenchmarkCase, res: InferResponse) -> tuple[bool, str]:
    """Verify expected answer, citation, tool output, or escalation invariants."""
    if not res.answer.strip():
        return False, "Empty answer"

    if case.expected_substring and case.expected_substring not in res.answer.lower():
        return False, f"Missing '{case.expected_substring}'"

    if case.category == "rag":
        docs = [s.doc_id for s in res.rag_sources]
        if not docs:
            return False, "No RAG citations"
        if case.expected_doc and case.expected_doc not in docs:
            return False, f"Expected {case.expected_doc}"
        return True, f"Cited {docs[0]}"

    if case.category == "high_risk":
        if not res.verifier_verdict:
            return False, "Missing verifier verdict"
        if case.expected_number is not None:
            matched = any(
                t.success
                and isinstance(t.result, (int, float))
                and abs(float(t.result) - case.expected_number) < 1e-3
                for t in res.tool_outputs
            )
            if not matched:
                return False, f"Expected tool={case.expected_number}"
        return True, "Tool + verifier passed"

    if case.category == "escalation":
        if not (res.escalated or res.promoted_by_policy) or res.route != "high_risk":
            return False, "Escalation gate failed"
        return True, f"Escalated -> {res.route}"

    if case.expected_number is not None:
        matched = any(
            t.success
            and isinstance(t.result, (int, float))
            and abs(float(t.result) - case.expected_number) < 1e-3
            for t in res.tool_outputs
        )
        if not matched:
            return False, f"Expected tool={case.expected_number}"
        return True, f"Route={res.route}, tool={case.expected_number}"

    return True, f"Route={res.route}"


def get_benchmark_metadata() -> tuple[int, dict[str, int]]:
    """Return total benchmark query count and per-category counts."""
    order = ("easy", "rag", "high_risk", "escalation")
    counts = {cat: 0 for cat in order}
    for case in BENCHMARK_SUITE:
        counts[case.category] = counts.get(case.category, 0) + 1
    return len(BENCHMARK_SUITE), counts


def run_benchmark_suite(
    request: BenchmarkRequest | None = None,
) -> BenchmarkResponse:
    """Execute the mixed benchmark suite in modeled or measured A/B mode."""
    req = request or BenchmarkRequest()
    is_measured = req.mode == "measured"
    results: list[BenchmarkQueryResult] = []
    route_breakdown: dict[str, int] = {"fast": 0, "moderate": 0, "high_risk": 0}

    total_neuro_latency = 0.0
    total_fixed_latency = 0.0
    total_neuro_cost = 0.0
    total_fixed_cost = 0.0
    escalated_count = 0
    passed_count = 0
    equivalent_count = 0
    execution_mode: ExecutionMode = "simulated"

    for case in BENCHMARK_SUITE:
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
            use_cache=False,
            learn_policy=False,
            use_learned_policy=False,
        )
        execution_mode = infer_res.execution_mode

        route_breakdown[infer_res.route] = route_breakdown.get(infer_res.route, 0) + 1
        if infer_res.escalated:
            escalated_count += 1

        passed, check_detail = _evaluate_accuracy(case, infer_res)
        if passed:
            passed_count += 1

        baseline = infer_res.baseline_comparison
        fixed_lat = baseline.fixed_heavy_latency_ms
        fixed_cost = baseline.fixed_heavy_cost_usd
        lat_saved_pct = baseline.latency_saved_pct
        cost_saved_pct = baseline.cost_saved_pct
        heavy_answer: str | None = None

        if is_measured:
            heavy_res = run_inference(
                InferRequest(
                    query=case.query,
                    budget_preference=budget_pref,
                    force_simulation=req.force_simulation,
                ),
                simulate_delay=False,
                use_cache=False,
                learn_policy=False,
                use_learned_policy=False,
                force_route="high_risk",
            )
            fixed_lat = heavy_res.total_latency_ms
            fixed_cost = heavy_res.total_cost_usd
            heavy_answer = heavy_res.answer
            lat_saved_pct = (
                round(((fixed_lat - infer_res.total_latency_ms) / fixed_lat) * 100.0, 2)
                if fixed_lat > 0
                else 0.0
            )
            cost_saved_pct = (
                round(((fixed_cost - infer_res.total_cost_usd) / fixed_cost) * 100.0, 2)
                if fixed_cost > 0
                else 0.0
            )
            if llm_client.compare_answers_equivalence(
                case.query,
                infer_res.answer,
                heavy_res.answer,
                force_simulation=req.force_simulation,
            ):
                equivalent_count += 1

        total_neuro_latency += infer_res.total_latency_ms
        total_fixed_latency += fixed_lat
        total_neuro_cost += infer_res.total_cost_usd
        total_fixed_cost += fixed_cost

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
                fixed_heavy_latency_ms=fixed_lat,
                latency_saved_pct=lat_saved_pct,
                neuroroute_cost_usd=infer_res.total_cost_usd,
                fixed_heavy_cost_usd=fixed_cost,
                cost_saved_pct=cost_saved_pct,
                tokens_used=infer_res.tokens_used,
                passed=passed,
                check_detail=check_detail,
                heavy_answer=heavy_answer,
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
    accuracy_pct = round((passed_count / total_queries) * 100.0, 2)
    agreement_pct = (
        round((equivalent_count / total_queries) * 100.0, 2)
        if is_measured
        else None
    )

    return BenchmarkResponse(
        execution_mode=execution_mode,
        measured=is_measured,
        answer_agreement_pct=agreement_pct,
        total_queries=total_queries,
        accuracy_pct=accuracy_pct,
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
