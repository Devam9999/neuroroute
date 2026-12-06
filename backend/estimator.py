"""Complexity & Risk Estimator for NeuroRoute dynamic pathway selection."""

from __future__ import annotations

import re
from typing import Literal

from sandbox import translate_money_question

RoutePath = Literal["fast", "moderate", "high_risk"]
ComplexityLabel = Literal["low", "medium", "high"]

_DOMAIN_DOC_KEYWORDS = {
    "policy",
    "leave",
    "pto",
    "sick",
    "carryover",
    "parental",
    "rate limit",
    "quota",
    "429",
    "retry",
    "refund",
    "cancellation",
    "prorated",
    "deploy",
    "deployment",
    "canary",
    "rollback",
    "migration",
    "incident",
    "runbook",
    "severity",
    "sev-1",
    "sev-2",
    "sla",
    "outage",
    "refund window",
    "return",
    "restocking",
    "vacation",
    "holiday",
    "rate-limit",
    "throttl",
    "postmortem",
    "on-call",
    "bereavement",
    "chargeback",
    "idempotency",
    "concurrency",
    "war-room",
    "sick",
    "wellness",
}

_HIGH_RISK_KEYWORDS = {
    "verify",
    "audit",
    "compliance",
    "legal",
    "financial",
    "calculate",
    "compute",
    "compound",
    "cagr",
    "roi",
    "margin",
    "probability",
    "analyze",
    "trade-off",
    "architecture",
    "security",
    "production",
    "critical",
    "multi-step",
    "step by step",
    "prove",
    "equation",
}

_MATH_PATTERN = re.compile(
    r"(\d+\s*[\+\-\*\/\%\^]\s*\d+)|(\d+(?:\.\d+)?%\s+of\s+\d+)|(\b(sum|mean|median|sqrt|average)\b)",
    re.IGNORECASE,
)

_TRIVIAL_ARITHMETIC = re.compile(
    r"^\s*(?:what\s+is\s+)?\d{1,4}\s*[\+\-\*\/]\s*\d{1,4}\s*\??\s*$",
    re.IGNORECASE,
)

_PLAIN_MATH_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?\s+at\s+\d+(?:\.\d+)?%\s+for\s+\d+(?:\.\d+)?\s+years?)"
    r"|(\broi\b.*\bcost\b.*\brevenue\b)",
    re.IGNORECASE,
)

_CONDITION_WORDS_RE = re.compile(
    r"\b(?:if|unless|when|in\s+case|provided)\b", re.IGNORECASE
)
_CONTRAST_WORDS_RE = re.compile(
    r"\b(?:but|however|although|even\s+though|except|yet|whereas)\b", re.IGNORECASE
)


def has_conflicting_conditions(query: str) -> bool:
    """Return True when a query contains both a condition word and a contrast word."""
    return bool(_CONDITION_WORDS_RE.search(query) and _CONTRAST_WORDS_RE.search(query))


def estimate_complexity(query: str, budget_preference: float = 0.5) -> dict:
    """
    Score query complexity and risk (0.0 to 1.0), allocate a computational budget,
    and select the initial pathway ('fast', 'moderate', or 'high_risk').

    budget_preference:
      0.0 = strict cost-saving (favors fast)
      0.5 = balanced
      1.0 = max accuracy (favors high_risk)
    """
    q = query.strip()
    lower = q.lower()
    words = q.split()
    word_count = len(words)
    budget_pref = max(0.0, min(1.0, float(budget_preference)))

    signals: list[str] = []
    score = 0.12

    # Length & multi-clause signals
    if word_count > 12:
        score += 0.14
        signals.append("multi_clause_query")
    if word_count > 26:
        score += 0.14
        signals.append("long_prompt")
    if q.count("?") > 1 or " and " in lower:
        score += 0.08
        signals.append("compound_request")

    # Domain / local RAG signals
    doc_hits = [kw for kw in _DOMAIN_DOC_KEYWORDS if kw in lower]
    if doc_hits:
        score += min(0.28, 0.18 + 0.04 * len(doc_hits))
        signals.append(f"domain_docs:{','.join(doc_hits[:3])}")

    # High-risk / analytical / math signals
    risk_hits = [kw for kw in _HIGH_RISK_KEYWORDS if kw in lower]
    if risk_hits:
        score += min(0.42, 0.22 + 0.07 * len(risk_hits))
        signals.append(f"high_risk:{','.join(risk_hits[:3])}")

    if _MATH_PATTERN.search(q):
        is_trivial_math = (
            bool(_TRIVIAL_ARITHMETIC.match(q))
            and not doc_hits
            and not risk_hits
            and budget_pref <= 0.6
        )
        if is_trivial_math:
            score += 0.08
            signals.append("trivial_arithmetic")
        else:
            score += 0.30
            signals.append("numeric_computation")
    elif _PLAIN_MATH_PATTERN.search(q):
        score += 0.30
        signals.append("numeric_computation")
    elif translate_money_question(q) is not None:
        score += 0.56
        signals.append("numeric_computation")

    if has_conflicting_conditions(q):
        score += 0.10
        signals.append("conflicting_conditions")

    # Budget preference adjustment (-0.20 at 0.0 cost-saving, +0.22 at 1.0 max-accuracy)
    budget_shift = (budget_pref - 0.5) * 0.42
    adjusted_score = max(0.02, min(0.99, round(score + budget_shift, 3)))

    # Select pathway & risk label
    if adjusted_score < 0.36:
        pathway: RoutePath = "fast"
        complexity_label: ComplexityLabel = "low"
        budget_tier = "minimal"
    elif adjusted_score < 0.68:
        pathway = "moderate"
        complexity_label = "medium"
        budget_tier = "standard"
    else:
        pathway = "high_risk"
        complexity_label = "high"
        budget_tier = "maximum"

    # Special guard: if strict cost-saving (<= 0.15) and not explicitly high-risk math, prefer fast
    if budget_pref <= 0.15 and "numeric_computation" not in signals and len(risk_hits) < 2:
        pathway = "fast"
        complexity_label = "low" if adjusted_score < 0.45 else "medium"
        budget_tier = "minimal"
        signals.append("budget_override_fast")

    reasoning = (
        f"Score {adjusted_score:.2f} (base {min(0.99, score):.2f}, "
        f"budget_pref={budget_pref:.2f}) -> {pathway} pathway "
        f"[{', '.join(signals) if signals else 'simple_direct_query'}]."
    )

    return {
        "complexity_score": adjusted_score,
        "risk_score": adjusted_score,
        "complexity_level": complexity_label,
        "pathway": pathway,
        "allocated_budget": budget_tier,
        "reasoning": reasoning,
        "signals": signals,
    }
