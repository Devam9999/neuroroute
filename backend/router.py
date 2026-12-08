"""NeuroRoute adaptive inference orchestrator (SNH-AI-02 pipeline)."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any, Iterator

import jsonschema

from config import settings
from database import (
    append_session_messages,
    find_semantic_cache_hit,
    get_cached_payload,
    get_measured_heavy_latency_avg,
    get_session_history,
    set_cached_payload,
)
from estimator import estimate_complexity
from learned_router import predict_route
from llm_client import estimate_tokens, llm_client
from offline_answers import (
    answer_careful,
    answer_conflicting_conditions,
    answer_fast,
    answer_from_docs,
    retrieve_conflicting_parts,
)
from policy import (
    classify_query_category,
    get_category_policy,
    record_policy_outcome,
)
from pricing import (
    MODEL_SPECS,
    calculate_cost_usd,
    get_model_spec,
)
from rag import rag_retriever
from sandbox import evaluate_expression, extract_math_expression, translate_money_question
from schemas import (
    BaselineComparison,
    ComplexitySummary,
    InferRequest,
    InferResponse,
    RagSource,
    RoutePath,
    StepTrace,
    ToolOutput,
)
from story import build_story

logger = logging.getLogger(__name__)

_NEXT_ROUTE: dict[RoutePath, RoutePath] = {
    "fast": "moderate",
    "moderate": "high_risk",
    "high_risk": "high_risk",
}

_AMBIGUITY_MARKERS = (
    "maybe",
    "unclear",
    "ambiguous",
    "contradict",
    "edge case",
    "not sure",
    "escalate",
    "trick",
    "hidden",
    "or should",
    "depends",
)


def _has_ambiguity_signal(query: str) -> bool:
    lower = query.lower()
    return any(marker in lower for marker in _AMBIGUITY_MARKERS)


def _resolve_contextual_math_query(
    query: str, history_turns: list[dict[str, str]]
) -> str:
    """Substitute pronoun references ('that'/'it') with the most recent number in history."""
    if not history_turns or extract_math_expression(query) is not None:
        return query
    if not re.search(r"\b(that|it)\b", query, re.IGNORECASE):
        return query
    for turn in reversed(history_turns):
        nums = re.findall(r"-?\d+(?:\.\d+)?", turn.get("content", ""))
        if nums:
            return re.sub(r"\b(that|it)\b", nums[-1], query, flags=re.IGNORECASE)
    return query


def _validate_json_schema(
    raw_text: str, schema: dict[str, Any]
) -> tuple[bool, str, str]:
    """Parse raw model output as JSON and validate against a JSON Schema."""
    cleaned = re.sub(
        r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE
    ).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return False, f"Invalid JSON: {exc.msg}", raw_text
    try:
        jsonschema.validate(instance=parsed, schema=schema)
    except (jsonschema.ValidationError, jsonschema.SchemaError) as exc:
        return False, f"Schema validation error: {exc.message}", raw_text
    return True, "JSON schema validation passed", json.dumps(parsed, indent=2)


def _cache_key(
    query: str,
    budget_preference: float,
    force_simulation: bool,
    use_learned_policy: bool = True,
    hallucination_check: bool = True,
    max_cost_usd: float | None = None,
    max_latency_ms: float | None = None,
    history_hash: str = "",
    schema_hash: str = "",
) -> str:
    normalized = re.sub(r"\s+", " ", query.strip().lower())
    models_sig = ",".join(
        get_model_spec(t).model_id
        for t in ("fast", "moderate", "complex", "verifier")
    )
    live_active = int(settings.gemini_configured and not force_simulation)
    return (
        f"{settings.cache_version}|{normalized}|{round(budget_preference, 2):.2f}"
        f"|{int(force_simulation)}|{live_active}|{models_sig}"
        f"|{int(use_learned_policy)}|{int(hallucination_check)}"
        f"|{max_cost_usd}|{max_latency_ms}|{history_hash}|{schema_hash}"
    )


def _budget_bucket(budget_preference: float) -> str:
    if budget_preference <= 0.25:
        return "low"
    if budget_preference >= 0.75:
        return "high"
    return "mid"


_DOC_GROUNDED_SYSTEM_PROMPT = (
    "You are a company assistant. Answer ONLY from the company documents provided. "
    "If the question has parts the documents do not cover, say clearly which part is not covered "
    "and suggest contacting the relevant team. Do not give general legal advice or rules from other countries. "
    "Keep the answer under 120 words. Cite the document title in brackets."
)

_PARTIAL_ANSWER_PHRASES = (
    "do not cover this case",
    "not covered",
    "doesn't cover",
    "does not cover",
    "please confirm with",
)


def _is_partial_answer(answer: str) -> bool:
    lower = (answer or "").lower()
    return any(phrase in lower for phrase in _PARTIAL_ANSWER_PHRASES)


def _display_name_for_model(model_id: str, tier: str) -> str:
    for spec in MODEL_SPECS.values():
        if spec.model_id == model_id:
            return spec.display_name
    return get_model_spec(tier).display_name


def _estimated_heavy_baseline(
    query: str, is_live: bool = False
) -> tuple[float, float, int | None]:
    p, c = estimate_tokens(query, "complex")
    cost = round(
        calculate_cost_usd("complex", p, c)
        + calculate_cost_usd("verifier", p + c, max(60, c // 3)),
        8,
    )
    sample_count: int | None = None
    measured_avg: float | None = None
    if is_live:
        measured_avg, count = get_measured_heavy_latency_avg(limit=50, min_samples=3)
        sample_count = count
    if measured_avg is not None:
        latency = measured_avg
    else:
        latency = round(
            MODEL_SPECS["complex"].target_latency_ms
            + MODEL_SPECS["verifier"].target_latency_ms,
            2,
        )
    return cost, latency, sample_count


def _build_cached_response(
    request: InferRequest,
    cached: dict,
    cache_type: str,
    similarity: float,
    cached_query: str,
) -> InferResponse:
    cached_baseline = cached.get("baseline_comparison") or {}
    fixed_latency = float(cached_baseline.get("fixed_heavy_latency_ms", 0.0))
    fixed_cost = float(cached_baseline.get("fixed_heavy_cost_usd", 0.0))
    if fixed_latency <= 0.0 or fixed_cost <= 0.0:
        fixed_cost, fixed_latency, _ = _estimated_heavy_baseline(request.query)
    basis = cached_baseline.get("basis", "estimated")
    if basis not in {"measured", "estimated"}:
        basis = "estimated"
    cache_latency = 2.4
    lat_saved = round(fixed_latency - cache_latency, 2)
    lat_saved_pct = (
        round((lat_saved / fixed_latency) * 100.0, 2) if fixed_latency else 0.0
    )
    label = (
        f"Semantic cache hit (sim={similarity:.2f}, matched='{cached_query[:50]}')"
        if cache_type == "semantic"
        else f"Cache hit for normalized query (route={cached['route']}, 0 tokens, $0.00)"
    )
    cached_step = StepTrace(
        step_id="cache_hit",
        name="Semantic Query Cache" if cache_type == "semantic" else "Normalized Query Cache",
        node_type="cache",
        tier=cached["route"],
        status="completed",
        latency_ms=cache_latency,
        tokens_used=0,
        cost_usd=0.0,
        timestamp_ms=cache_latency,
        detail=label,
    )
    cached_route_path = cached.get("route_path")
    if not cached_route_path:
        init_r = cached.get("initial_route", cached["route"])
        cached_route_path = (
            [init_r, cached["route"]] if init_r != cached["route"] else [cached["route"]]
        )
    res = InferResponse(
        query=request.query,
        execution_mode=cached["execution_mode"],
        fallback_reason=cached.get("fallback_reason"),
        answer=cached["answer"],
        route=cached["route"],
        initial_route=cached["initial_route"],
        route_path=list(cached_route_path),
        complexity=ComplexitySummary(**cached["complexity"]),
        confidence=float(cached["confidence"]),
        confidence_method=str(cached.get("confidence_method", "heuristic")),
        escalated=False,
        budget_capped=bool(cached.get("budget_capped", False)),
        escalation_reason=None,
        total_latency_ms=cache_latency,
        total_cost_usd=0.0,
        tokens_used=0,
        prompt_tokens=0,
        completion_tokens=0,
        steps=[cached_step],
        rag_sources=[RagSource(**s) for s in cached.get("rag_sources", [])],
        tool_outputs=[ToolOutput(**t) for t in cached.get("tool_outputs", [])],
        verifier_verdict=cached.get("verifier_verdict"),
        verified=bool(cached.get("verified", False)),
        verifier_mode=cached.get("verifier_mode", "not_run"),
        answer_source=cached.get("answer_source", "built_in_engine"),
        answer_model=cached.get("answer_model"),
        fallback_steps=list(cached.get("fallback_steps", [])),
        answer_completeness=cached.get("answer_completeness", "complete"),
        offline_source=cached.get("offline_source"),
        cache_hit=True,
        cache_type=cache_type,  # type: ignore[arg-type]
        cache_similarity=similarity,
        cached_query=cached_query,
        policy_category=cached.get("policy_category"),
        promoted_by_policy=bool(cached.get("promoted_by_policy", False)),
        active_threshold=float(cached.get("active_threshold", settings.confidence_threshold)),
        baseline_comparison=BaselineComparison(
            fixed_heavy_latency_ms=fixed_latency,
            fixed_heavy_cost_usd=fixed_cost,
            latency_saved_ms=lat_saved,
            latency_saved_pct=lat_saved_pct,
            cost_saved_usd=fixed_cost,
            cost_saved_pct=100.0,
            basis=basis,
        ),
    )
    res.story = build_story(res, [], False)
    return res


def iter_inference(
    request: InferRequest,
    simulate_delay: bool = True,
    use_cache: bool = True,
    learn_policy: bool = True,
    use_learned_policy: bool = True,
    force_route: RoutePath | None = None,
) -> Iterator[tuple[str, Any]]:
    """
    Execute the full SNH-AI-02 pipeline as an event generator, yielding:
      ('step', StepTrace) as each node completes,
      ('token', str) chunks for streamed answer text, and
      ('result', InferResponse) at termination.
    """
    history_turns: list[dict[str, str]] = []
    if request.history is not None:
        history_turns = [
            {"role": m.role, "content": m.content} for m in request.history[-6:]
        ]
    elif request.session_id:
        history_turns = get_session_history(request.session_id, limit=6)

    history_block = "\n".join(
        f"{t['role'].capitalize()}: {t['content']}" for t in history_turns
    )
    contextual_query = (
        f"Conversation history:\n{history_block}\n\nCurrent query: {request.query}"
        if history_block
        else request.query
    )
    history_hash = (
        hashlib.sha256(history_block.encode("utf-8")).hexdigest()[:12]
        if history_block
        else ""
    )

    schema_hash = (
        hashlib.sha256(
            json.dumps(request.response_schema, sort_keys=True).encode("utf-8")
        ).hexdigest()[:12]
        if request.response_schema is not None
        else ""
    )

    effective_use_cache = use_cache and force_route is None
    cache_key = _cache_key(
        request.query,
        request.budget_preference,
        request.force_simulation,
        use_learned_policy,
        request.hallucination_check,
        request.max_cost_usd,
        request.max_latency_ms,
        history_hash=history_hash,
        schema_hash=schema_hash,
    )
    if effective_use_cache and use_learned_policy:
        cached = get_cached_payload(cache_key)
        if cached is not None:
            res = _build_cached_response(
                request,
                cached,
                cache_type="exact",
                similarity=1.0,
                cached_query=str(cached.get("query", request.query)),
            )
            if request.session_id and force_route is None:
                append_session_messages(request.session_id, request.query, res.answer)
            yield ("step", res.steps[0])
            yield ("token", res.answer)
            yield ("result", res)
            return
    steps: list[StepTrace] = []
    emitted_idx = 0
    cumulative_ms = 0.0
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost_usd = 0.0
    rag_sources: list[RagSource] = []
    tool_outputs: list[ToolOutput] = []
    verifier_verdict: str | None = None
    verified: bool = False
    offline_source: str | None = None
    first_complex_cost: float | None = None
    first_complex_latency: float | None = None
    first_verifier_cost: float | None = None
    first_verifier_latency: float | None = None

    def flush_steps() -> Iterator[tuple[str, StepTrace]]:
        nonlocal emitted_idx
        while emitted_idx < len(steps):
            yield ("step", steps[emitted_idx])
            emitted_idx += 1

    def add_step(
        step_id: str,
        name: str,
        node_type: str,
        tier: str,
        latency_ms: float,
        tokens_used: int = 0,
        cost_usd: float = 0.0,
        status: str = "completed",
        detail: str = "",
    ) -> None:
        nonlocal cumulative_ms
        cumulative_ms = round(cumulative_ms + latency_ms, 2)
        logger.info(
            "step=%s tier=%s latency_ms=%.1f total_ms=%.1f",
            step_id,
            tier,
            latency_ms,
            cumulative_ms,
        )
        steps.append(
            StepTrace(
                step_id=step_id,
                name=name,
                node_type=node_type,
                tier=tier,
                status=status,  # type: ignore[arg-type]
                latency_ms=round(latency_ms, 2),
                tokens_used=tokens_used,
                cost_usd=round(cost_usd, 8),
                timestamp_ms=cumulative_ms,
                detail=detail,
            )
        )

    # 1. Input
    add_step(
        step_id="input",
        name="Query Input",
        node_type="input",
        tier="system",
        latency_ms=1.2,
        detail=f"Received query ({len(request.query.split())} words, budget_pref={request.budget_preference:.2f})",
    )
    yield from flush_steps()

    # 2. Complexity Estimator + Retrieval Pre-Check
    est_dict = estimate_complexity(contextual_query, request.budget_preference)
    complexity = ComplexitySummary(**est_dict)
    initial_route: RoutePath = complexity.pathway

    pre_chunks = rag_retriever.retrieve(contextual_query, top_k=1)
    has_relevant_doc = bool(
        pre_chunks and pre_chunks[0].score >= settings.rag_min_cite_score
    )
    has_ownership = (
        re.search(r"\b(our|my company|we|us)\b", request.query.lower()) is not None
    )
    if initial_route == "fast" and pre_chunks:
        top_chunk = pre_chunks[0]
        if top_chunk.score >= settings.rag_route_min_score or (
            has_ownership and top_chunk.score >= settings.rag_min_cite_score
        ):
            initial_route = "moderate"
            complexity.pathway = "moderate"
            complexity.signals.append(f"rag_precheck:{top_chunk.doc_id}")
    elif initial_route == "moderate" and not has_relevant_doc:
        fallback_initial: RoutePath = (
            "high_risk"
            if complexity.complexity_score >= 0.55
            or "conflicting_conditions" in complexity.signals
            else "fast"
        )
        initial_route = fallback_initial
        complexity.pathway = fallback_initial

    if use_learned_policy and force_route is None:
        learned_pred = predict_route(request.query)
        if learned_pred is not None:
            pred_route, pred_prob = learned_pred
            initial_route = pred_route
            complexity.pathway = pred_route
            complexity.signals.append(f"learned_router:{pred_prob:.2f}")

    if force_route is not None:
        initial_route = force_route
        complexity.pathway = force_route
        complexity.signals.append(f"forced_route:{force_route}")

    add_step(
        step_id="estimator",
        name="Complexity & Risk Estimator",
        node_type="estimator",
        tier="system",
        latency_ms=6.8,
        detail=complexity.reasoning,
    )
    yield from flush_steps()

    # 3. Online Policy Check & Model/Tool Graph Generation
    policy_category = classify_query_category(
        request.query, initial_route, complexity.signals
    )
    budget_bucket = _budget_bucket(request.budget_preference)
    query_embedding = None

    if (
        effective_use_cache
        and use_learned_policy
        and policy_category != "math_logic"
        and not history_turns
        and request.response_schema is None
    ):
        query_embedding = llm_client.embed_text(
            request.query, force_simulation=request.force_simulation
        )
        current_numbers = set(re.findall(r"-?\d+(?:\.\d+)?", request.query))
        sem_hit = find_semantic_cache_hit(
            query_embedding=query_embedding,
            policy_category=policy_category,
            budget_bucket=budget_bucket,
            min_sim=settings.semantic_cache_min_sim,
            current_numbers=current_numbers,
        )
        if sem_hit is not None:
            sem_payload, sim_score, orig_query = sem_hit
            res = _build_cached_response(
                request,
                sem_payload,
                cache_type="semantic",
                similarity=sim_score,
                cached_query=orig_query,
            )
            yield ("step", res.steps[0])
            yield ("token", res.answer)
            yield ("result", res)
            return

    current_route: RoutePath = initial_route
    route_path: list[str] = [initial_route]
    promoted_by_policy = False
    promoted_to: str | None = None
    active_threshold = settings.confidence_threshold
    graph_detail = f"Constructed dynamic execution DAG for '{current_route}' pathway"

    if use_learned_policy and force_route is None:
        learned_policy = get_category_policy(policy_category)
        active_threshold = learned_policy.dynamic_threshold
        if (
            learned_policy.dynamic_threshold < settings.confidence_threshold
            and current_route != "high_risk"
        ):
            promoted_route: RoutePath = (
                "high_risk"
                if policy_category == "ambiguous"
                or learned_policy.dynamic_threshold <= 0.55
                or (current_route == "fast" and not has_relevant_doc)
                else _NEXT_ROUTE[current_route]
            )
            if promoted_route != current_route:
                promoted_by_policy = True
                promoted_to = promoted_route
                route_path.append(promoted_route)
                graph_detail = (
                    f"Policy learner promoted {current_route} -> {promoted_route} "
                    f"(category={policy_category}, threshold={learned_policy.dynamic_threshold:.2f})"
                )
                current_route = promoted_route

    add_step(
        step_id="graph_gen",
        name="Model/Tool Graph Generation",
        node_type="planner",
        tier=current_route,
        latency_ms=3.5,
        detail=graph_detail,
    )
    yield from flush_steps()

    # 3b. Pre-model AST Sandbox on ANY route (extracted or translated math)
    tool_context = ""
    math_source: str | None = None
    math_query = _resolve_contextual_math_query(request.query, history_turns)
    math_expr = extract_math_expression(math_query)
    if math_expr:
        math_source = "extracted"
    elif "numeric_computation" in complexity.signals:
        math_expr = translate_money_question(math_query) or llm_client.translate_math_expression(
            math_query, force_simulation=request.force_simulation
        )
        if math_expr:
            math_source = "translated"

    if math_expr:
        eval_res = evaluate_expression(math_expr)
        tool_outputs.append(
            ToolOutput(
                tool="python_ast_sandbox",
                expression=eval_res["expression"],
                result=eval_res["result"],
                success=eval_res["success"],
                error=eval_res["error"],
                source=math_source,  # type: ignore[arg-type]
            )
        )
        add_step(
            step_id="sandbox_tool_pre",
            name="Python AST Sandbox",
            node_type="tool",
            tier=current_route,
            latency_ms=14.0,
            detail=f"Evaluated '{math_expr}' ({math_source}) -> {eval_res['result']}",
        )
        yield from flush_steps()
        if eval_res["success"]:
            tool_context = (
                f"\nVerified Python Sandbox Result: {math_expr} = {eval_res['result']}"
            )

    # 4. Execution + Confidence Check + Automatic Escalation Loop (max 2 hops)
    threshold = settings.confidence_threshold
    escalated = False
    escalation_events: list[dict[str, Any]] = []
    budget_capped = False
    escalation_reason: str | None = None
    answer = ""
    confidence = 0.0
    confidence_method = "heuristic"
    execution_mode = "simulated"
    fallback_reason: str | None = None
    had_live_step = False
    had_fallback_step = False
    fallback_steps: list[str] = []
    answer_source: str = "built_in_engine"
    answer_model: str | None = None
    verifier_mode: str = "not_run"
    schema_error_hint: str = ""

    def _record_step_fallback(step_label: str, reason: str | None) -> None:
        nonlocal had_fallback_step, fallback_reason
        had_fallback_step = True
        if step_label not in fallback_steps:
            fallback_steps.append(step_label)
        if reason and not fallback_reason:
            fallback_reason = reason

    for hop in range(3):
        validation_failed = False
        validation_detail: str | None = None
        if current_route == "fast":
            fast_prompt = f"{contextual_query}{tool_context}{schema_error_hint}"
            llm_res = llm_client.generate(
                prompt=fast_prompt,
                tier="fast",
                system_instruction="Answer concisely and accurately.",
                force_simulation=request.force_simulation,
                simulate_delay=simulate_delay,
                hallucination_check=request.hallucination_check,
                response_schema=request.response_schema,
                original_query=request.query,
                signals=complexity.signals,
                has_tool_result=any(t.success for t in tool_outputs),
            )
            if llm_res.execution_mode == "live":
                had_live_step = True
                answer_source = "live_model"
                answer_model = _display_name_for_model(llm_res.model_id, "fast")
            else:
                _record_step_fallback("Quick answer", llm_res.fallback_reason)
                answer_source = "built_in_engine"
                answer_model = None
            total_prompt_tokens += llm_res.prompt_tokens
            total_completion_tokens += llm_res.completion_tokens
            total_cost_usd += llm_res.cost_usd
            if (
                request.response_schema is None
                and llm_res.execution_mode == "simulated"
            ):
                if tool_outputs and tool_outputs[-1].success:
                    answer = f"{tool_outputs[-1].expression} = {tool_outputs[-1].result}."
                    offline_source = "calculator"
                else:
                    answer, offline_source = answer_fast(request.query)
            else:
                answer = llm_res.text
            confidence = llm_res.confidence
            confidence_method = llm_res.confidence_method
            if _has_ambiguity_signal(request.query) and confidence >= threshold:
                confidence = 0.62

            add_step(
                step_id=f"fast_model_{hop}",
                name="Fast Model (Flash-Lite)",
                node_type="model",
                tier="fast",
                latency_ms=llm_res.latency_ms,
                tokens_used=llm_res.prompt_tokens + llm_res.completion_tokens,
                cost_usd=llm_res.cost_usd,
                detail=(
                    f"Model={llm_res.model_id}, confidence={confidence:.2f}"
                    + (f", failover_from={llm_res.failover_from}" if llm_res.failover_from else "")
                ),
            )
            if request.hallucination_check and llm_res.agreement_score is not None:
                s1, s2 = llm_res.sample_texts or ("", "")
                disagreed = llm_res.agreement_score < 0.6
                add_step(
                    step_id=f"consistency_{hop}",
                    name="Self-Consistency Check",
                    node_type="consistency",
                    tier="fast",
                    latency_ms=2.0,
                    status="escalated" if disagreed else "completed",
                    detail=(
                        f"agreement={llm_res.agreement_score:.2f} | "
                        f"S1: {s1} | S2: {s2} | "
                        f"decision={'DISAGREEMENT -> escalate' if disagreed else 'CONSISTENT'}"
                    ),
                )
            yield from flush_steps()

        elif current_route == "moderate":
            chunks = rag_retriever.retrieve(contextual_query, top_k=2)
            rag_sources = [
                RagSource(
                    doc_id=c.doc_id,
                    title=c.title,
                    score=c.score,
                    snippet=c.snippet,
                )
                for c in chunks
                if c.score >= settings.rag_min_cite_score
            ]
            add_step(
                step_id=f"rag_retrieve_{hop}",
                name="Local RAG Retriever",
                node_type="rag",
                tier="moderate",
                latency_ms=18.5,
                detail=(
                    f"Retrieved {len(rag_sources)} doc chunks: "
                    + (", ".join(c.doc_id for c in rag_sources) if rag_sources else "none")
                ),
            )
            yield from flush_steps()

            strong_sources = [c for c in rag_sources if c.score >= settings.rag_min_cite_score]
            context_block = "\n".join(
                f"[{c.title} ({c.doc_id}) | score={c.score}] {c.snippet}"
                for c in strong_sources
            )
            rag_prompt = (
                f"Company Documents:\n{context_block}\n\nQuestion: {contextual_query}{tool_context}{schema_error_hint}"
                if context_block
                else f"{contextual_query}{tool_context}{schema_error_hint}"
            )
            moderate_system = (
                _DOC_GROUNDED_SYSTEM_PROMPT
                if strong_sources
                else "Answer grounded in the retrieved context and cite source filenames. Keep the answer under 150 words."
            )
            llm_res = llm_client.generate(
                prompt=rag_prompt,
                tier="moderate",
                system_instruction=moderate_system,
                force_simulation=request.force_simulation,
                simulate_delay=simulate_delay,
                hallucination_check=request.hallucination_check,
                response_schema=request.response_schema,
                original_query=request.query,
                signals=complexity.signals,
                has_tool_result=any(t.success for t in tool_outputs),
            )
            if llm_res.execution_mode == "live":
                had_live_step = True
                answer_source = "live_model"
                answer_model = _display_name_for_model(llm_res.model_id, "moderate")
            else:
                _record_step_fallback("Look it up", llm_res.fallback_reason)
                answer_source = "built_in_engine"
                answer_model = None
            total_prompt_tokens += llm_res.prompt_tokens
            total_completion_tokens += llm_res.completion_tokens
            total_cost_usd += llm_res.cost_usd

            if (
                request.response_schema is None
                and llm_res.execution_mode == "simulated"
                and tool_outputs
                and tool_outputs[-1].success
            ):
                answer = f"{tool_outputs[-1].expression} = {tool_outputs[-1].result}."
                offline_source = "calculator"
            elif (
                request.response_schema is None
                and llm_res.execution_mode == "simulated"
            ):
                answer = answer_from_docs(
                    request.query, rag_sources, signals=complexity.signals
                )
                offline_source = "documents"
            else:
                answer = llm_res.text

            confidence = llm_res.confidence
            confidence_method = llm_res.confidence_method
            if _has_ambiguity_signal(request.query) and "verify" in request.query.lower():
                confidence = min(confidence, 0.68)

            add_step(
                step_id=f"moderate_model_{hop}",
                name="Medium Model (Flash + RAG)",
                node_type="model",
                tier="moderate",
                latency_ms=llm_res.latency_ms,
                tokens_used=llm_res.prompt_tokens + llm_res.completion_tokens,
                cost_usd=llm_res.cost_usd,
                detail=(
                    f"Model={llm_res.model_id}, confidence={confidence:.2f}"
                    + (f", failover_from={llm_res.failover_from}" if llm_res.failover_from else "")
                ),
            )
            if request.hallucination_check and llm_res.agreement_score is not None:
                s1, s2 = llm_res.sample_texts or ("", "")
                disagreed = llm_res.agreement_score < 0.6
                add_step(
                    step_id=f"consistency_{hop}",
                    name="Self-Consistency Check",
                    node_type="consistency",
                    tier="moderate",
                    latency_ms=2.0,
                    status="escalated" if disagreed else "completed",
                    detail=(
                        f"agreement={llm_res.agreement_score:.2f} | "
                        f"S1: {s1} | S2: {s2} | "
                        f"decision={'DISAGREEMENT -> escalate' if disagreed else 'CONSISTENT'}"
                    ),
                )
            yield from flush_steps()

        else:  # high_risk
            # Optional RAG enrichment if domain docs match or policy is rag_policy/ambiguous
            has_doc_signal = any(
                s.startswith("domain_docs:") for s in complexity.signals
            )
            if not rag_sources and (
                has_doc_signal
                or policy_category in {"rag_policy", "ambiguous"}
                or "conflicting_conditions" in complexity.signals
            ):
                chunks = rag_retriever.retrieve(contextual_query, top_k=2)
                rag_sources = [
                    RagSource(
                        doc_id=c.doc_id,
                        title=c.title,
                        score=c.score,
                        snippet=c.snippet,
                    )
                    for c in chunks
                    if c.score >= settings.rag_min_cite_score
                ]

            part_matches = (
                retrieve_conflicting_parts(request.query)
                if "conflicting_conditions" in complexity.signals
                else []
            )
            if part_matches:
                seen_doc_snips = {(s.doc_id, s.snippet) for s in rag_sources}
                for _, src in part_matches:
                    key = (src.doc_id, src.snippet)
                    if key not in seen_doc_snips:
                        seen_doc_snips.add(key)
                        rag_sources.append(
                            RagSource(
                                doc_id=src.doc_id,
                                title=src.title,
                                score=src.score,
                                snippet=src.snippet,
                            )
                        )

            strong_sources = [c for c in rag_sources if c.score >= settings.rag_min_cite_score]
            context_block = "\n".join(
                f"[{c.title} ({c.doc_id}) | score={c.score}] {c.snippet}"
                for c in strong_sources
            )
            if strong_sources and part_matches:
                parts_block = "\n".join(
                    f"- Part: {part_text}\n  Document [{src.title}]: {src.snippet}"
                    for part_text, src in part_matches
                )
                heavy_prompt = (
                    f"Company Documents:\n{context_block}\n\n"
                    f"Answer each part of the question separately using only the documents above:\n{parts_block}\n\n"
                    f"Question: {contextual_query}{tool_context}{schema_error_hint}"
                )
            elif context_block:
                heavy_prompt = (
                    f"Company Documents:\n{context_block}\n\n"
                    f"Question: {contextual_query}{tool_context}{schema_error_hint}"
                )
            else:
                heavy_prompt = f"{contextual_query}{tool_context}{schema_error_hint}"

            complex_system = (
                _DOC_GROUNDED_SYSTEM_PROMPT
                if strong_sources
                else "Perform thorough multi-step reasoning and incorporate any verified tool outputs. Keep the answer under 150 words."
            )
            llm_res = llm_client.generate(
                prompt=heavy_prompt,
                tier="complex",
                system_instruction=complex_system,
                force_simulation=request.force_simulation,
                simulate_delay=simulate_delay,
                response_schema=request.response_schema,
            )
            if llm_res.execution_mode == "live":
                had_live_step = True
                answer_source = "live_model"
                answer_model = _display_name_for_model(llm_res.model_id, "complex")
            else:
                _record_step_fallback("Careful analysis", llm_res.fallback_reason)
                answer_source = "built_in_engine"
                answer_model = None
            total_prompt_tokens += llm_res.prompt_tokens
            total_completion_tokens += llm_res.completion_tokens
            total_cost_usd += llm_res.cost_usd
            if first_complex_cost is None:
                first_complex_cost = llm_res.cost_usd
                first_complex_latency = llm_res.latency_ms

            if (
                request.response_schema is None
                and llm_res.execution_mode == "simulated"
            ):
                if "conflicting_conditions" in complexity.signals and not any(
                    t.success for t in tool_outputs
                ):
                    answer, used_chunks = answer_conflicting_conditions(request.query)
                    rag_sources = [
                        RagSource(
                            doc_id=c.doc_id,
                            title=c.title,
                            score=c.score,
                            snippet=c.snippet,
                        )
                        for c in used_chunks
                    ]
                    offline_source = "documents" if rag_sources else "none"
                else:
                    answer = answer_careful(
                        request.query,
                        tool_outputs,
                        rag_sources,
                        signals=complexity.signals,
                    )
                    if any(t.success for t in tool_outputs):
                        offline_source = "calculator"
                    elif any(s.score >= 0.25 for s in rag_sources):
                        offline_source = "documents"
                    else:
                        _, offline_source = answer_fast(request.query)
            else:
                answer = llm_res.text

            add_step(
                step_id=f"complex_reasoner_{hop}",
                name="Deep Reasoner (Pro)",
                node_type="model",
                tier="high_risk",
                latency_ms=llm_res.latency_ms,
                tokens_used=llm_res.prompt_tokens + llm_res.completion_tokens,
                cost_usd=llm_res.cost_usd,
                detail=(
                    f"Model={llm_res.model_id}, raw_confidence={llm_res.confidence:.2f}"
                    + (f", failover_from={llm_res.failover_from}" if llm_res.failover_from else "")
                ),
            )

            # Secondary Verifier model check with real authority (max 1 retry on fail)
            ver_res = llm_client.verify(
                query=request.query,
                answer=answer,
                tool_context=tool_context,
                force_simulation=request.force_simulation,
                simulate_delay=simulate_delay,
            )
            total_prompt_tokens += ver_res.prompt_tokens
            total_completion_tokens += ver_res.completion_tokens
            total_cost_usd += ver_res.cost_usd
            if first_verifier_cost is None:
                first_verifier_cost = ver_res.cost_usd
                first_verifier_latency = ver_res.latency_ms
            is_intentional_offline = bool(
                request.force_simulation
                or ver_res.fallback_reason
                in {
                    "Forced simulation requested",
                    "GEMINI_API_KEY not configured; running deterministic simulation",
                }
            )
            add_step(
                step_id=f"verifier_{hop}",
                name="Secondary Verifier Model",
                node_type="verifier",
                tier="high_risk",
                latency_ms=ver_res.latency_ms,
                tokens_used=ver_res.prompt_tokens + ver_res.completion_tokens,
                cost_usd=ver_res.cost_usd,
                status=(
                    "failed"
                    if ver_res.verdict == "fail"
                    or (ver_res.execution_mode == "simulated" and not is_intentional_offline)
                    else "completed"
                ),
                detail=(
                    (
                        "Second check skipped (built-in engine)"
                        if is_intentional_offline
                        else "Second check unavailable (AI busy)"
                    )
                    if ver_res.execution_mode == "simulated"
                    else f"{ver_res.verdict.upper()}: {ver_res.issues} (score={ver_res.score:.2f})"
                ),
            )

            if ver_res.verdict == "fail":
                retry_prompt = (
                    f"{heavy_prompt}\nA reviewer found these issues: {ver_res.issues}. Fix them."
                )
                retry_res = llm_client.generate(
                    prompt=retry_prompt,
                    tier="complex",
                    system_instruction=complex_system,
                    force_simulation=request.force_simulation,
                    simulate_delay=simulate_delay,
                )
                if retry_res.execution_mode == "live":
                    had_live_step = True
                    answer_source = "live_model"
                    answer_model = _display_name_for_model(retry_res.model_id, "complex")
                else:
                    _record_step_fallback("Careful analysis", retry_res.fallback_reason)
                    answer_source = "built_in_engine"
                    answer_model = None
                total_prompt_tokens += retry_res.prompt_tokens
                total_completion_tokens += retry_res.completion_tokens
                total_cost_usd += retry_res.cost_usd
                if (
                    request.response_schema is None
                    and retry_res.execution_mode == "simulated"
                ):
                    answer = answer_careful(request.query, tool_outputs, rag_sources)
                else:
                    answer = retry_res.text

                add_step(
                    step_id=f"complex_reasoner_{hop}_retry",
                    name="Deep Reasoner (Pro Retry)",
                    node_type="model",
                    tier="high_risk",
                    latency_ms=retry_res.latency_ms,
                    tokens_used=retry_res.prompt_tokens + retry_res.completion_tokens,
                    cost_usd=retry_res.cost_usd,
                    detail=f"Model={retry_res.model_id}, retry_after_verifier_fail",
                )

                ver_res = llm_client.verify(
                    query=request.query,
                    answer=answer,
                    tool_context=tool_context,
                    force_simulation=request.force_simulation,
                    simulate_delay=simulate_delay,
                )
                total_prompt_tokens += ver_res.prompt_tokens
                total_completion_tokens += ver_res.completion_tokens
                total_cost_usd += ver_res.cost_usd
                add_step(
                    step_id=f"verifier_{hop}_retry",
                    name="Secondary Verifier Model (Retry)",
                    node_type="verifier",
                    tier="high_risk",
                    latency_ms=ver_res.latency_ms,
                    tokens_used=ver_res.prompt_tokens + ver_res.completion_tokens,
                    cost_usd=ver_res.cost_usd,
                    status=(
                        "failed"
                        if ver_res.verdict == "fail"
                        or (ver_res.execution_mode == "simulated" and not is_intentional_offline)
                        else "completed"
                    ),
                    detail=(
                        (
                            "Second check skipped (built-in engine)"
                            if is_intentional_offline
                            else "Second check unavailable (AI busy)"
                        )
                        if ver_res.execution_mode == "simulated"
                        else f"{ver_res.verdict.upper()}: {ver_res.issues} (score={ver_res.score:.2f})"
                    ),
                )

            if ver_res.execution_mode == "simulated":
                is_intentional_offline = bool(
                    request.force_simulation
                    or ver_res.fallback_reason
                    in {
                        "Forced simulation requested",
                        "GEMINI_API_KEY not configured; running deterministic simulation",
                    }
                )
                _record_step_fallback("Second check", ver_res.fallback_reason)
                verifier_mode = "skipped_offline" if is_intentional_offline else "failed"
                verifier_verdict = (
                    "Verification runs only with the live AI."
                    if is_intentional_offline
                    else None
                )
                verified = False
            else:
                had_live_step = True
                verifier_mode = "live"
                verifier_verdict = f"{ver_res.verdict.upper()}: {ver_res.issues}"
                verified = (
                    ver_res.verdict == "pass"
                    and "fail" not in verifier_verdict.lower()
                )
            confidence = ver_res.score
            confidence_method = "verifier"

        if request.response_schema is not None:
            schema_ok, val_detail, formatted_json = _validate_json_schema(
                answer, request.response_schema
            )
            if schema_ok:
                answer = formatted_json
                add_step(
                    step_id=f"schema_val_{hop}",
                    name="JSON Schema Validation",
                    node_type="schema",
                    tier=current_route,
                    latency_ms=1.5,
                    status="completed",
                    detail=val_detail,
                )
            else:
                validation_failed = True
                validation_detail = val_detail
                schema_error_hint = (
                    f"\nPrevious output failed JSON schema validation: {val_detail}. "
                    "Fix and return valid JSON."
                )
                add_step(
                    step_id=f"schema_val_{hop}",
                    name="JSON Schema Validation",
                    node_type="schema",
                    tier=current_route,
                    latency_ms=1.5,
                    status="escalated" if current_route != "high_risk" and hop < 2 else "failed",
                    detail=val_detail,
                )
                if current_route == "high_risk":
                    verified = False
            yield from flush_steps()

        # 5. Confidence Check & Escalation Decision
        should_escalate = (
            current_route != "high_risk"
            and (
                confidence < threshold
                or _has_ambiguity_signal(request.query)
                or validation_failed
            )
            and hop < 2
        )
        if should_escalate:
            if current_route == "fast":
                next_route: RoutePath = "moderate" if has_relevant_doc else "high_risk"
            else:
                next_route = _NEXT_ROUTE[current_route]
            next_pricing_tier = "moderate" if next_route == "moderate" else "complex"
            est_prompt_tokens = max(80, len(request.query.split()) * 4)
            est_completion_tokens = 180 if next_route == "moderate" else 320
            hop_cost = calculate_cost_usd(
                next_pricing_tier, est_prompt_tokens, est_completion_tokens
            )
            hop_latency = MODEL_SPECS[next_pricing_tier].target_latency_ms
            if next_route == "high_risk":
                hop_cost += calculate_cost_usd(
                    "verifier", est_prompt_tokens + est_completion_tokens, 60
                )
                hop_latency += MODEL_SPECS["verifier"].target_latency_ms

            exceeds_cost = (
                request.max_cost_usd is not None
                and (total_cost_usd + hop_cost) > request.max_cost_usd
            )
            exceeds_latency = (
                request.max_latency_ms is not None
                and (cumulative_ms + hop_latency) > request.max_latency_ms
            )
            if exceeds_cost or exceeds_latency:
                budget_capped = True
                cap_detail = (
                    f"Blocked escalation {current_route} -> {next_route}: "
                    f"projected cost=${total_cost_usd + hop_cost:.6f}, "
                    f"latency={cumulative_ms + hop_latency:.1f}ms"
                )
                add_step(
                    step_id=f"budget_cap_{hop}",
                    name="Budget Cap",
                    node_type="budget",
                    tier=current_route,
                    latency_ms=1.0,
                    status="capped",
                    detail=cap_detail,
                )
                break

            reason = (
                f"Schema validation failed: {validation_detail}"
                if validation_failed
                else f"Confidence {confidence:.2f} < {threshold:.2f}"
                if confidence < threshold
                else "Ambiguity/uncertainty signal detected; upgrading pathway"
            )
            escalated = True
            escalation_reason = reason
            route_path.append(next_route)
            escalation_events.append(
                {
                    "from_route": current_route,
                    "to_route": next_route,
                    "confidence": round(confidence, 2),
                    "threshold": threshold,
                    "reason": (
                        "low_confidence"
                        if confidence < threshold
                        else "uncertain_wording"
                    ),
                }
            )
            add_step(
                step_id=f"escalation_{hop}",
                name=f"Auto-Escalation ({current_route} -> {next_route})",
                node_type="escalation",
                tier=next_route,
                latency_ms=4.0,
                status="escalated",
                detail=reason,
            )
            yield from flush_steps()
            current_route = next_route
            continue

        add_step(
            step_id=f"confidence_check_{hop}",
            name="Confidence Gate & Termination",
            node_type="gate",
            tier=current_route,
            latency_ms=1.5,
            detail=f"Passed gate: confidence={confidence:.2f} >= {threshold:.2f}",
        )
        yield from flush_steps()
        break

    if had_live_step and had_fallback_step:
        execution_mode = "mixed"
    elif had_live_step:
        execution_mode = "live"
    else:
        execution_mode = "simulated"

    answer_completeness = "partial" if _is_partial_answer(answer) else "complete"
    if current_route == "high_risk" and verifier_mode != "live":
        confidence = min(confidence, 0.80)
    if answer_completeness == "partial":
        confidence = min(confidence, 0.70)

    yield from flush_steps()

    # 6. Baseline Comparison vs Fixed Heavy Pipeline (for this exact query)
    if (
        first_complex_cost is not None
        and first_complex_latency is not None
        and first_verifier_cost is not None
        and first_verifier_latency is not None
    ):
        fixed_cost = round(first_complex_cost + first_verifier_cost, 8)
        fixed_latency = round(first_complex_latency + first_verifier_latency, 2)
        basis: str = "measured"
        baseline_sample_count: int | None = None
    else:
        fixed_cost, fixed_latency, baseline_sample_count = _estimated_heavy_baseline(
            request.query, is_live=(execution_mode == "live")
        )
        basis = "estimated"

    latency_saved_ms = round(fixed_latency - cumulative_ms, 2)
    latency_saved_pct = round((latency_saved_ms / fixed_latency) * 100.0, 2) if fixed_latency else 0.0
    cost_saved_usd = round(fixed_cost - total_cost_usd, 8)
    cost_saved_pct = round((cost_saved_usd / fixed_cost) * 100.0, 2) if fixed_cost else 0.0

    response = InferResponse(
        query=request.query,
        execution_mode=execution_mode,  # type: ignore[arg-type]
        fallback_reason=fallback_reason,
        answer=answer,
        route=current_route,
        initial_route=initial_route,
        route_path=route_path,
        complexity=complexity,
        confidence=round(confidence, 3),
        confidence_method=confidence_method,
        escalated=escalated,
        budget_capped=budget_capped,
        escalation_reason=escalation_reason,
        total_latency_ms=round(cumulative_ms, 2),
        total_cost_usd=round(total_cost_usd, 8),
        tokens_used=total_prompt_tokens + total_completion_tokens,
        prompt_tokens=total_prompt_tokens,
        completion_tokens=total_completion_tokens,
        steps=steps,
        rag_sources=rag_sources,
        tool_outputs=tool_outputs,
        verifier_verdict=verifier_verdict,
        verified=verified,
        verifier_mode=verifier_mode,  # type: ignore[arg-type]
        answer_source=answer_source,  # type: ignore[arg-type]
        answer_model=answer_model,
        fallback_steps=fallback_steps,
        answer_completeness=answer_completeness,  # type: ignore[arg-type]
        offline_source=offline_source,
        cache_hit=False,
        policy_category=policy_category,
        promoted_by_policy=promoted_by_policy,
        active_threshold=round(active_threshold, 3),
        baseline_comparison=BaselineComparison(
            fixed_heavy_latency_ms=fixed_latency,
            fixed_heavy_cost_usd=fixed_cost,
            latency_saved_ms=latency_saved_ms,
            latency_saved_pct=latency_saved_pct,
            cost_saved_usd=cost_saved_usd,
            cost_saved_pct=cost_saved_pct,
            basis=basis,  # type: ignore[arg-type]
            baseline_sample_count=baseline_sample_count,
        ),
    )
    response.story = build_story(
        response, escalation_events, promoted_by_policy, promoted_to
    )

    if learn_policy:
        record_policy_outcome(
            policy_category, escalated, trace_id=response.trace_id
        )
    should_cache = (
        effective_use_cache
        and not history_turns
        and not (execution_mode in {"simulated", "mixed"} and not request.force_simulation)
    )
    if should_cache:
        if query_embedding is None:
            query_embedding = llm_client.embed_text(
                request.query, force_simulation=request.force_simulation
            )
        set_cached_payload(
            cache_key,
            response,
            embedding=query_embedding.tobytes(),
            policy_category=policy_category,
            budget_bucket=budget_bucket,
        )

    if request.session_id and force_route is None:
        append_session_messages(request.session_id, request.query, response.answer)

    words = response.answer.split(" ")
    for i in range(0, len(words), 4):
        piece = " ".join(words[i : i + 4])
        if i + 4 < len(words):
            piece += " "
        yield ("token", piece)

    yield ("result", response)


def run_inference(
    request: InferRequest,
    simulate_delay: bool = True,
    use_cache: bool = True,
    learn_policy: bool = True,
    use_learned_policy: bool = True,
    force_route: RoutePath | None = None,
) -> InferResponse:
    """Consume iter_inference and return the final InferResponse."""
    final_response: InferResponse | None = None
    for event_type, payload in iter_inference(
        request=request,
        simulate_delay=simulate_delay,
        use_cache=use_cache,
        learn_policy=learn_policy,
        use_learned_policy=use_learned_policy,
        force_route=force_route,
    ):
        if event_type == "result":
            final_response = payload
    assert final_response is not None
    return final_response
