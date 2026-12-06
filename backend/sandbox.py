"""Safe AST-based Python math and statistics expression evaluator."""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import math
import operator
import re
import statistics
from typing import Any

MAX_SEQ_LEN = 1000
MAX_INT_DIGITS = 1000
MAX_POW_EXP = 100
MAX_POW_BASE = 10**6
EVAL_TIMEOUT_S = 1.0

_BINARY_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS: dict[str, Any] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "len": len,
    "sqrt": math.sqrt,
    "pow": pow,
    "mean": statistics.mean,
    "median": statistics.median,
    "stdev": statistics.stdev,
}

_PERCENT_OF_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", re.IGNORECASE
)
_PERCENT_LITERAL_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_TERM_RE = r"(?:(?:sum|mean|median|stdev|sqrt|round|min|max|abs|pow)\s*\([^)]+\)|[\d\.\(\)]+)"
_MATH_EXPR_RE = re.compile(
    rf"({_TERM_RE}(?:\s*(?:\*\*|[\+\-\*\/\^])\s*{_TERM_RE})+|(?:sum|mean|median|stdev|sqrt|round|min|max|abs|pow)\s*\([^)]+\))"
)


def _normalize_expression(expr: str) -> str:
    normalized = expr.strip().replace("^", "**")
    normalized = _PERCENT_OF_RE.sub(r"((\1 / 100.0) * \2)", normalized)
    normalized = _PERCENT_LITERAL_RE.sub(r"(\1 / 100.0)", normalized)
    return normalized


def _check_int_bounds(value: Any) -> Any:
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value).bit_length() > MAX_INT_DIGITS * 3.33:
            raise ValueError("Integer result exceeds safe digit limit")
    return value


def _check_pow_bounds(left: Any, right: Any) -> None:
    if isinstance(right, (int, float)) and abs(right) > MAX_POW_EXP:
        raise ValueError("Exponent out of safe bounds")
    if (
        isinstance(left, (int, float))
        and isinstance(right, (int, float))
        and abs(left) > MAX_POW_BASE
        and abs(right) > 10
    ):
        raise ValueError("Power base and exponent out of safe bounds")


def _eval_node(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return _check_int_bounds(node.value)
    if isinstance(node, (ast.List, ast.Tuple)):
        if len(node.elts) > MAX_SEQ_LEN:
            raise ValueError(f"Sequence length exceeds {MAX_SEQ_LEN}")
        return [_eval_node(elt) for elt in node.elts]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _check_int_bounds(_UNARY_OPS[type(node.op)](_eval_node(node.operand)))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Mult) and (
            isinstance(left, (list, tuple)) or isinstance(right, (list, tuple))
        ):
            raise ValueError("Sequence repetition not allowed")
        if isinstance(node.op, ast.Pow):
            _check_pow_bounds(left, right)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("Division by zero")
        return _check_int_bounds(_BINARY_OPS[type(node.op)](left, right))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        func_name = node.func.id
        if func_name not in _SAFE_FUNCS or node.keywords:
            raise ValueError(f"Disallowed function call: {func_name}")
        args = [_eval_node(arg) for arg in node.args]
        if func_name == "pow" and len(args) >= 2:
            _check_pow_bounds(args[0], args[1])
        return _check_int_bounds(_SAFE_FUNCS[func_name](*args))
    raise ValueError(f"Unsupported or unsafe AST node: {type(node).__name__}")


def _parse_and_eval(normalized: str) -> Any:
    tree = ast.parse(normalized, mode="eval")
    return _eval_node(tree)


def evaluate_expression(expr: str) -> dict[str, Any]:
    """Safely evaluate a math/statistics expression using Python's AST."""
    normalized = _normalize_expression(expr)
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(_parse_and_eval, normalized)
        result = future.result(timeout=EVAL_TIMEOUT_S)
        if isinstance(result, float):
            result = round(result, 6)
        elif (
            isinstance(result, int)
            and not isinstance(result, bool)
            and len(str(abs(result))) > 30
        ):
            result = str(result)
        return {
            "expression": expr,
            "normalized": normalized,
            "result": result,
            "success": True,
            "error": None,
        }
    except FuturesTimeoutError:
        return {
            "expression": expr,
            "normalized": normalized,
            "result": None,
            "success": False,
            "error": "Evaluation timed out",
        }
    except Exception as exc:
        return {
            "expression": expr,
            "normalized": normalized,
            "result": None,
            "success": False,
            "error": str(exc),
        }
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def extract_math_expression(query: str) -> str | None:
    """Extract a calculable math or percentage expression from natural language, if present."""
    pct_match = _PERCENT_OF_RE.search(query)
    if pct_match:
        return pct_match.group(0)
    expr_match = _MATH_EXPR_RE.search(query)
    if expr_match:
        return expr_match.group(1)
    return None


_COMPOUND_PLAIN_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s+at\s+(\d+(?:\.\d+)?)%\s+for\s+(\d+(?:\.\d+)?)\s+years?",
    re.IGNORECASE,
)
_ROI_PLAIN_RE = re.compile(
    r"roi.*?cost\s+(?:is|=)?\s*(\d+(?:\.\d+)?).*?revenue\s+(?:is|=)?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


_CUR = r"(?:(?:₹|rs\.?|inr|\$)\s*)?"
_CUR_TAIL = r"(?:\s*(?:rupees|dollars))?"
_AMT = rf"{_CUR}(\d[\d,]*(?:\.\d+)?){_CUR_TAIL}"

_MONEY_COMPOUND_RE = re.compile(
    rf"{_AMT}\s+at\s+(\d+(?:\.\d+)?)%\s*(?:(?:a\s+year|per\s+year|per\s+annum|annually|p\.a\.))?\s*for\s+(\d+(?:\.\d+)?)\s+years?",
    re.IGNORECASE,
)
_MONEY_PERCENT_RE = re.compile(
    rf"(\d+(?:\.\d+)?)%\s+(?:gst|tax|discount|tip|of)\s+(?:(?:on|of)\s+)?{_AMT}",
    re.IGNORECASE,
)
_MONEY_ROI_RE = re.compile(
    rf"\bcost\s+(?:(?:is|was|of)\s+)?{_AMT}.*?\b(?:revenue|return|sold\s+for|income)\s+(?:(?:is|was|of)\s+)?{_AMT}",
    re.IGNORECASE,
)


def _strip_commas(num_str: str) -> str:
    return num_str.replace(",", "")


def translate_money_question(query: str) -> str | None:
    """Translate plain-language money questions (compound growth, % tax/discount, ROI) to math."""
    compound = _MONEY_COMPOUND_RE.search(query)
    if compound:
        amount, rate, years = compound.groups()
        return f"{_strip_commas(amount)} * (1 + {rate}/100) ** {years}"
    pct = _MONEY_PERCENT_RE.search(query)
    if pct:
        rate, amount = pct.groups()
        return f"{_strip_commas(amount)} * {rate} / 100"
    roi = _MONEY_ROI_RE.search(query)
    if roi:
        cost, revenue = roi.groups()
        return f"({_strip_commas(revenue)} - {_strip_commas(cost)}) / {_strip_commas(cost)} * 100"
    return None


def translate_plain_math(query: str) -> str | None:
    """Translate common plain-language financial math phrasing into a Python expression."""
    translated = translate_money_question(query)
    if translated is not None:
        return translated
    compound = _COMPOUND_PLAIN_RE.search(query)
    if compound:
        principal, rate, years = compound.groups()
        return f"{principal} * (1 + {rate}/100) ** {years}"
    roi = _ROI_PLAIN_RE.search(query)
    if roi:
        cost, revenue = roi.groups()
        return f"({revenue} - {cost}) / {cost} * 100"
    return None
