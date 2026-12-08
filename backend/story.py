"""Truthful plain-English summary builder derived strictly from execution facts."""

from __future__ import annotations

from typing import Any

from schemas import InferResponse

_PLAIN_ROUTE: dict[str, str] = {
    "fast": "Quick answer",
    "moderate": "Look it up",
    "high_risk": "Careful analysis",
}

_LEVEL_MAP: dict[str, str] = {
    "low": "easy",
    "medium": "medium",
    "high": "hard",
}


def _plain(route: str) -> str:
    return _PLAIN_ROUTE.get(route, route)


def _format_reasons(signals: list[str]) -> str:
    phrases: list[str] = []
    for sig in signals:
        if sig == "numeric_computation":
            phrases.append("it contains a calculation")
        elif sig == "trivial_arithmetic":
            phrases.append("it is simple arithmetic")
        elif sig.startswith("domain_docs:"):
            kws = [k.strip() for k in sig.split(":", 1)[1].split(",") if k.strip()][:2]
            if kws:
                phrases.append(f"it mentions company topics ({', '.join(kws)})")
        elif sig.startswith("high_risk:"):
            kws = [k.strip() for k in sig.split(":", 1)[1].split(",") if k.strip()][:2]
            if kws:
                phrases.append(f"it uses high-stakes words ({', '.join(kws)})")
        elif sig in {"multi_clause_query", "long_prompt"}:
            phrases.append("it is a long, multi-part question")
        elif sig == "compound_request":
            phrases.append("it asks more than one thing")
        elif sig == "conflicting_conditions":
            phrases.append("it has conditions that pull in different directions")
        if len(phrases) == 2:
            break
    if not phrases:
        return "it is short and straightforward"
    return " and ".join(phrases)


def build_story(
    resp: InferResponse,
    escalation_events: list[dict[str, Any]],
    promoted_by_policy: bool,
    promoted_to: str | None = None,
) -> list[str]:
    """Build a list of factual plain-English sentences describing what happened."""
    if resp.cache_hit:
        return [
            "This exact question was answered before, so the saved answer was reused instantly at no cost."
        ]

    lines: list[str] = []

    # b) Difficulty
    level = _LEVEL_MAP.get(resp.complexity.complexity_level, resp.complexity.complexity_level)
    reason = _format_reasons(resp.complexity.signals)
    lines.append(f"Difficulty check: {level}, because {reason}.")

    # c) Promoted by policy
    if promoted_by_policy:
        target_route = promoted_to or resp.route
        lines.append(
            f"Past results show questions like this usually need extra care, so it was sent straight to {_plain(target_route)}."
        )

    # d) Escalation events
    for ev in escalation_events:
        from_plain = _plain(str(ev["from_route"]))
        to_plain = _plain(str(ev["to_route"]))
        if ev.get("reason") == "low_confidence":
            conf_pct = round(float(ev["confidence"]) * 100)
            thr_pct = round(float(ev["threshold"]) * 100)
            lines.append(
                f"{from_plain} was only {conf_pct}% sure (needs {thr_pct}%), so it was passed up to {to_plain}."
            )
        else:
            lines.append(
                f"The question sounds uncertain, so it was passed up from {from_plain} to {to_plain} for extra care."
            )

    # e) No escalation and no promotion
    if not escalation_events and not promoted_by_policy:
        conf_pct = round(float(resp.confidence) * 100)
        lines.append(
            f"{_plain(resp.route)} was confident enough ({conf_pct}%), so no second opinion was needed."
        )

    # f) RAG sources >= 0.25
    strong_docs = [s for s in resp.rag_sources if s.score >= 0.25]
    if strong_docs:
        seen_titles: list[str] = []
        for s in strong_docs:
            if s.title not in seen_titles:
                seen_titles.append(s.title)
        lines.append(f"Looked up: {', '.join(seen_titles)}.")

    # g) Calculator tool outputs
    for tool in resp.tool_outputs:
        if tool.success:
            res_val = tool.result
            if isinstance(res_val, float) and res_val.is_integer():
                res_str = str(int(res_val))
            else:
                res_str = str(res_val)
            lines.append(f"Calculator computed {tool.expression} = {res_str} exactly.")

    # h) Verification
    verifier_mode = getattr(resp, "verifier_mode", "not_run")
    if verifier_mode == "live":
        if resp.verified is True:
            lines.append("A second AI reviewed the answer and found no problems.")
        else:
            lines.append("A second AI reviewed the answer and flagged issues.")
    elif verifier_mode == "failed":
        lines.append(
            "The second check could not run because the AI was busy, so this answer was not independently checked."
        )
    elif verifier_mode == "skipped_offline":
        lines.append(
            "The extra review step only runs with the live AI, so this answer was not independently checked."
        )

    # i) Offline no-answer
    if resp.offline_source == "none":
        lines.append("Offline mode couldn't fully answer this; a live AI would be needed.")

    # j) Time
    sec = f"{resp.total_latency_ms / 1000.0:.2f}"
    if escalation_events or promoted_by_policy:
        lines.append(
            f"Took {sec}s, longer than a quick answer because it was handled with extra care."
        )
    else:
        lines.append(f"Took {sec}s.")

    return lines
