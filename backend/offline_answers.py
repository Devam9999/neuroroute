"""Deterministic offline answer engine for simulation mode (no network, no randomness)."""

from __future__ import annotations

import re
from typing import Any

from estimator import _DOMAIN_DOC_KEYWORDS
from rag import rag_retriever
from sandbox import (
    _MONEY_COMPOUND_RE,
    _MONEY_PERCENT_RE,
    _MONEY_ROI_RE,
    evaluate_expression,
    extract_math_expression,
)

_STOPWORDS = {
    "the", "is", "a", "an", "and", "or", "of", "to", "in", "for",
    "on", "with", "at", "by", "from", "what", "how", "when", "where",
    "who", "which", "why", "many", "are", "our", "we", "us", "do",
    "does", "can", "if", "be", "this", "that", "it", "my", "your",
    "summarize", "explain", "tell", "me", "about", "please",
}

FACTS: list[dict[str, Any]] = [
    {
        "patterns": [["capital", "france"]],
        "answer": "The capital of France is Paris.",
    },
    {
        "patterns": [["429"]],
        "answer": (
            'HTTP 429 "Too Many Requests" means the client sent too many requests '
            "in a given time and is being rate-limited; retry after the time in the "
            "Retry-After header."
        ),
    },
    {
        "patterns": [["json", "stand"]],
        "answer": "JSON stands for JavaScript Object Notation.",
    },
    {
        "patterns": [["primary", "colors"], ["primary", "colours"]],
        "answer": (
            "The three primary colors (in traditional color theory) are red, "
            "yellow and blue. For light (RGB) they are red, green and blue."
        ),
    },
    {
        "patterns": [["hamlet"]],
        "answer": "Hamlet was written by William Shakespeare (around 1600).",
    },
    {
        "patterns": [["http", "stand"]],
        "answer": "HTTP stands for HyperText Transfer Protocol.",
    },
    {
        "patterns": [["api", "stand"]],
        "answer": "API stands for Application Programming Interface.",
    },
    {
        "patterns": [["capital", "india"]],
        "answer": "The capital of India is New Delhi.",
    },
    {
        "patterns": [["capital", "japan"]],
        "answer": "The capital of Japan is Tokyo.",
    },
    {
        "patterns": [["capital", "united states"], ["capital", "usa"]],
        "answer": "The capital of the United States is Washington, D.C.",
    },
    {
        "patterns": [["capital", "united kingdom"], ["capital", "uk"]],
        "answer": "The capital of the United Kingdom is London.",
    },
    {
        "patterns": [["capital", "germany"]],
        "answer": "The capital of Germany is Berlin.",
    },
    {
        "patterns": [["speed", "light"]],
        "answer": "The speed of light in a vacuum is approximately 299,792,458 meters per second.",
    },
    {
        "patterns": [["boiling", "water"]],
        "answer": "Pure water boils at 100 °C (212 °F) at standard sea-level atmospheric pressure.",
    },
    {
        "patterns": [["freezing", "water"]],
        "answer": "Pure water freezes at 0 °C (32 °F) at standard atmospheric pressure.",
    },
    {
        "patterns": [["how", "many", "planets"], ["planets", "solar", "system"]],
        "answer": "There are 8 planets in the Solar System: Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune.",
    },
    {
        "patterns": [["largest", "planet"]],
        "answer": "Jupiter is the largest planet in the Solar System.",
    },
    {
        "patterns": [["chemical", "symbol", "water"], ["formula", "water"]],
        "answer": "The chemical formula for water is H2O.",
    },
    {
        "patterns": [["days", "leap", "year"]],
        "answer": "A leap year has 366 days, with February having 29 days instead of 28.",
    },
    {
        "patterns": [["sql", "stand"]],
        "answer": "SQL stands for Structured Query Language.",
    },
    {
        "patterns": [["cpu", "stand"]],
        "answer": "CPU stands for Central Processing Unit.",
    },
]

_CONVERSION_RE = re.compile(
    r"(-?\d+(?:\.\d+)?)\s*°?\s*"
    r"(celsius|fahrenheit|km|kilometers?|kilometres?|miles?|mi|kg|kilograms?|pounds?|lbs?|meters?|metres?|m|feet|foot|ft|c|f)"
    r"\s+(?:to|in|into)\s+°?\s*"
    r"(celsius|fahrenheit|km|kilometers?|kilometres?|miles?|mi|kg|kilograms?|pounds?|lbs?|meters?|metres?|m|feet|foot|ft|c|f)\b",
    re.IGNORECASE,
)


def _canon_unit(raw: str) -> str:
    u = raw.lower().rstrip("s")
    if u in {"c", "celsiu"}:
        return "c"
    if u in {"f", "fahrenheit"}:
        return "f"
    if u in {"km", "kilometer", "kilometre"}:
        return "km"
    if u in {"mi", "mile"}:
        return "mi"
    if u in {"kg", "kilogram"}:
        return "kg"
    if u in {"lb", "pound"}:
        return "lb"
    if u in {"m", "meter", "metre"}:
        return "m"
    if u in {"ft", "feet", "foot"}:
        return "ft"
    return u


def _fmt_num(val: float, decimals: int = 2) -> str:
    if isinstance(val, int) or (isinstance(val, float) and val.is_integer()):
        return str(int(val))
    text = f"{val:.{decimals}f}".rstrip("0").rstrip(".")
    return text


def answer_conversion(query: str) -> str | None:
    """Perform exact regex-based unit conversions rounded to 2 decimals."""
    match = _CONVERSION_RE.search(query)
    if not match:
        return None
    raw_val, src_raw, dst_raw = match.groups()
    val = float(raw_val)
    src = _canon_unit(src_raw)
    dst = _canon_unit(dst_raw)

    if src == "c" and dst == "f":
        out = val * 9.0 / 5.0 + 32.0
        return f"{_fmt_num(val)} °C = {_fmt_num(out)} °F  (formula: °F = °C × 9/5 + 32)."
    if src == "f" and dst == "c":
        out = (val - 32.0) * 5.0 / 9.0
        return f"{_fmt_num(val)} °F = {_fmt_num(out)} °C  (formula: °C = (°F − 32) × 5/9)."
    if src == "km" and dst == "mi":
        out = val * 0.621371
        return f"{_fmt_num(val)} km = {_fmt_num(out)} miles  (formula: miles = km × 0.621371)."
    if src == "mi" and dst == "km":
        out = val / 0.621371
        return f"{_fmt_num(val)} miles = {_fmt_num(out)} km  (formula: km = miles ÷ 0.621371)."
    if src == "kg" and dst == "lb":
        out = val * 2.20462
        return f"{_fmt_num(val)} kg = {_fmt_num(out)} lb  (formula: lb = kg × 2.20462)."
    if src == "lb" and dst == "kg":
        out = val / 2.20462
        return f"{_fmt_num(val)} lb = {_fmt_num(out)} kg  (formula: kg = lb ÷ 2.20462)."
    if src == "m" and dst == "ft":
        out = val * 3.28084
        return f"{_fmt_num(val)} m = {_fmt_num(out)} ft  (formula: ft = m × 3.28084)."
    if src == "ft" and dst == "m":
        out = val / 3.28084
        return f"{_fmt_num(val)} ft = {_fmt_num(out)} m  (formula: m = ft ÷ 3.28084)."
    return None


def _fmt_calc_result(result: Any) -> str:
    if isinstance(result, bool):
        return str(result)
    if isinstance(result, int):
        return str(result)
    if isinstance(result, float):
        if result.is_integer():
            return str(int(result))
        return f"{result:.10f}".rstrip("0").rstrip(".")
    return str(result)


def answer_arithmetic(query: str) -> str | None:
    """Evaluate arithmetic via the AST sandbox if a math expression is present."""
    expr = extract_math_expression(query)
    if not expr:
        return None
    res = evaluate_expression(expr)
    if not res["success"]:
        return None
    return f"{res['expression']} = {_fmt_calc_result(res['result'])}"


def answer_fast(query: str) -> tuple[str, str]:
    """Resolve simple queries using calculator, unit conversion, or built-in facts."""
    arith = answer_arithmetic(query)
    if arith is not None:
        return arith, "calculator"

    conv = answer_conversion(query)
    if conv is not None:
        return conv, "conversion"

    norm = re.sub(r"[^a-z0-9\s]", " ", query.lower())
    norm_tokens = set(norm.split())
    for entry in FACTS:
        for kw_set in entry["patterns"]:
            if all(kw in norm_tokens or kw in norm for kw in kw_set):
                return entry["answer"], "built_in_facts"

    return (
        "I can't answer this in offline mode. With a live AI connected, "
        "this question would be answered by the Quick model.",
        "none",
    )


def _strip_markdown(text: str) -> str:
    cleaned = text.replace("**", "").replace("`", "")
    cleaned = re.sub(r"^#+\s*", "", cleaned)
    cleaned = re.sub(r"(?:^|\s)-\s+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _query_terms(text: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[a-z0-9_]+", text.lower())
        if t not in _STOPWORDS and len(t) > 1
    }


_CONTRAST_SPLIT_RE = re.compile(
    r"\b(?:even\s+though|but|however|although|except|yet|whereas)\b",
    re.IGNORECASE,
)


def _best_rule_for_part(
    part: str, exclude_item: str | None = None
) -> tuple[str, str, str, float, Any] | None:
    """Return (item_text, title, doc_id, score, source_chunk) for the best matching rule."""
    chunks = rag_retriever.retrieve(
        part, top_k=2, domain_keywords=_DOMAIN_DOC_KEYWORDS
    )
    q_terms = _query_terms(part)
    q_domain_terms = q_terms & _DOMAIN_DOC_KEYWORDS
    valid = [
        c
        for c in chunks
        if getattr(c, "score", 0.0) >= 0.25
        or (
            q_domain_terms
            and getattr(c, "score", 0.0) >= 0.15
            and bool(q_domain_terms & _query_terms(str(getattr(c, "snippet", ""))))
        )
    ]
    if not valid:
        return None
    best: tuple[int, float, int, str, str, str, Any] | None = None
    for doc_idx, src in enumerate(valid):
        doc_id = str(getattr(src, "doc_id", ""))
        title = str(getattr(src, "title", doc_id))
        snippet = _strip_markdown(str(getattr(src, "snippet", "")))
        items = [
            p.strip()
            for p in re.split(r"(?<=[.!?])\s+|\s+-\s+", snippet)
            if p.strip()
        ]
        if not items and snippet:
            items = [snippet]
        for item_idx, item in enumerate(items):
            if exclude_item is not None and item == exclude_item:
                continue
            overlap = len(q_terms & _query_terms(item))
            if overlap <= 0:
                continue
            cand = (overlap, float(src.score), -doc_idx * 100 - item_idx, item, title, doc_id, src)
            if best is None or cand[:3] > best[:3]:
                best = cand
    if best is None:
        return None
    _, score, _, item, title, doc_id, src = best
    return item, title, doc_id, score, src


def retrieve_conflicting_parts(query: str) -> list[tuple[str, Any]]:
    """Return per-part (clause_text, source_chunk) matches for conflicting-conditions queries."""
    split_match = _CONTRAST_SPLIT_RE.search(query)
    if not split_match:
        return []

    part1 = query[: split_match.start()].strip(" ,;:-?!")
    part2 = query[split_match.end() :].strip(" ,;:-?!")

    m1 = _best_rule_for_part(part1) if part1 else None
    m2 = _best_rule_for_part(part2) if part2 else None

    if m1 is not None and m2 is not None and m1[0] == m2[0]:
        if m1[3] >= m2[3]:
            m2 = _best_rule_for_part(part2, exclude_item=m1[0])
        else:
            m1 = _best_rule_for_part(part1, exclude_item=m2[0])

    parts: list[tuple[str, Any]] = []
    if part1 and m1 is not None:
        parts.append((part1, m1[4]))
    if part2 and m2 is not None:
        parts.append((part2, m2[4]))
    return parts


def answer_conflicting_conditions(query: str) -> tuple[str, list[Any]]:
    """Split a conflicting-conditions query and answer each part from retrieved docs."""
    split_match = _CONTRAST_SPLIT_RE.search(query)
    if not split_match:
        return (
            "Your question has two conditions that point in different directions. "
            "Because these conditions conflict, please confirm with the relevant team before acting.",
            [],
        )

    part1 = query[: split_match.start()].strip(" ,;:-?!")
    part2 = query[split_match.end() :].strip(" ,;:-?!")

    m1 = _best_rule_for_part(part1) if part1 else None
    m2 = _best_rule_for_part(part2) if part2 else None

    if m1 is not None and m2 is not None and m1[0] == m2[0]:
        if m1[3] >= m2[3]:
            m2 = _best_rule_for_part(part2, exclude_item=m1[0])
        else:
            m1 = _best_rule_for_part(part1, exclude_item=m2[0])

    used_sources: list[Any] = []
    seen_keys: set[tuple[str, str]] = set()
    for m in (m1, m2):
        if m is not None:
            src = m[4]
            key = (str(getattr(src, "doc_id", "")), str(getattr(src, "snippet", "")))
            if key not in seen_keys:
                seen_keys.add(key)
                used_sources.append(src)

    def _fmt_part(part_text: str, match: tuple[str, str, str, float, Any] | None) -> str:
        if match is None:
            return f'On "{part_text}": the company documents do not cover this case.'
        item, title, doc_id, _, _ = match
        rule_text = item.rstrip(".")
        return f'On "{part_text}": {rule_text} ({title}, {doc_id}).'

    lines = [
        "Your question has two conditions that point in different directions.",
        _fmt_part(part1, m1),
        _fmt_part(part2, m2),
        "Because these conditions conflict, please confirm with the relevant team before acting.",
    ]
    return "\n".join(lines), used_sources


def answer_from_docs(
    query: str, rag_sources: list[Any], signals: list[str] | None = None
) -> str:
    """Synthesize an answer from local RAG sources with score >= 0.25."""
    if signals and "conflicting_conditions" in signals:
        text, _ = answer_conflicting_conditions(query)
        return text

    valid_sources = [s for s in rag_sources if getattr(s, "score", 0.0) >= 0.25]
    if not valid_sources:
        return (
            "I couldn't find this in the company documents. "
            "Please check with the relevant team."
        )

    q_terms = _query_terms(query)
    candidates: list[tuple[int, int, str, str, str]] = []

    for doc_idx, src in enumerate(valid_sources):
        doc_id = str(getattr(src, "doc_id", ""))
        title = str(getattr(src, "title", doc_id))
        snippet = _strip_markdown(str(getattr(src, "snippet", "")))
        parts = [
            p.strip()
            for p in re.split(r"(?<=[.!?])\s+|\s+-\s+", snippet)
            if p.strip()
        ]
        if not parts and snippet:
            parts = [snippet]
        for item_idx, item in enumerate(parts):
            overlap = len(q_terms & _query_terms(item))
            candidates.append((overlap, -doc_idx * 100 - item_idx, doc_id, title, item))

    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    if not candidates:
        return (
            "I couldn't find this in the company documents. "
            "Please check with the relevant team."
        )

    top_score = candidates[0][0]
    filtered = [
        c
        for idx, c in enumerate(candidates)
        if idx == 0 or (top_score > 0 and c[0] >= 0.5 * top_score)
    ]

    by_doc: dict[str, tuple[str, list[str]]] = {}
    for _, _, doc_id, title, item in filtered:
        if doc_id not in by_doc:
            if len(by_doc) >= 2:
                continue
            by_doc[doc_id] = (title, [])
        if len(by_doc[doc_id][1]) < 2:
            by_doc[doc_id][1].append(item)

    sentences: list[str] = []
    for doc_id, (title, items) in by_doc.items():
        joined = " ".join(items)
        sentences.append(f"According to {title} ({doc_id}): {joined}")
    return " ".join(sentences)


def _currency_symbol(query: str) -> str:
    lower = query.lower()
    if "₹" in query or re.search(r"\b(?:rs\.?|inr|rupees)\b", lower):
        return "₹"
    if "$" in query or re.search(r"\bdollars?\b", lower):
        return "$"
    return ""


def _fmt_money_input(num_str: str) -> str:
    val = float(num_str.replace(",", ""))
    if val.is_integer():
        return f"{int(val):,}"
    return f"{val:,.2f}"


def _describe_translated_money(query: str, expression: str, result: Any) -> str | None:
    if isinstance(result, bool) or not isinstance(result, (int, float)):
        return None
    sym = _currency_symbol(query)
    res_fmt = f"{float(result):,.2f}"
    compound = _MONEY_COMPOUND_RE.search(query)
    if compound:
        amount, rate, years = compound.groups()
        return (
            f"{sym}{_fmt_money_input(amount)} at {rate}% a year for {years} years "
            f"grows to {sym}{res_fmt}."
        )
    pct = _MONEY_PERCENT_RE.search(query)
    if pct:
        rate, amount = pct.groups()
        return f"{rate}% of {sym}{_fmt_money_input(amount)} is {sym}{res_fmt}."
    if _MONEY_ROI_RE.search(query):
        return f"The return on investment is {res_fmt}%."
    return None


def answer_careful(
    query: str,
    tool_outputs: list[Any],
    rag_sources: list[Any],
    signals: list[str] | None = None,
) -> str:
    """Resolve high-risk queries from exact calculator output, docs, or built-in facts."""
    successful_tools = [t for t in tool_outputs if getattr(t, "success", False)]
    valid_docs = [s for s in rag_sources if getattr(s, "score", 0.0) >= 0.25]

    if successful_tools:
        last_tool = successful_tools[-1]
        exact = f"Calculated exactly: {last_tool.expression} = {_fmt_calc_result(last_tool.result)}."
        if getattr(last_tool, "source", None) == "translated":
            plain = _describe_translated_money(
                query, last_tool.expression, last_tool.result
            )
            if plain:
                base = f"{plain} ({exact})"
            else:
                base = exact
        else:
            base = exact
        if valid_docs:
            return f"{base} {answer_from_docs(query, valid_docs)}"
        return base

    if signals and "conflicting_conditions" in signals:
        text, _ = answer_conflicting_conditions(query)
        return text

    if valid_docs:
        return answer_from_docs(query, valid_docs)

    fast_text, fast_src = answer_fast(query)
    if fast_src != "none":
        return fast_text

    return (
        "This question needs a live AI for a full answer. Offline, I can only "
        "answer from built-in facts, company documents and the calculator."
    )
