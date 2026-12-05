"""Safe AST-based Python math and statistics expression evaluator."""

from __future__ import annotations

import ast
import math
import operator
import re
import statistics
from typing import Any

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


def _eval_node(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval_node(elt) for elt in node.elts]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and abs(right) > 100:
            raise ValueError("Exponent out of safe bounds")
        return _BINARY_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        func_name = node.func.id
        if func_name not in _SAFE_FUNCS or node.keywords:
            raise ValueError(f"Disallowed function call: {func_name}")
        args = [_eval_node(arg) for arg in node.args]
        return _SAFE_FUNCS[func_name](*args)
    raise ValueError(f"Unsupported or unsafe AST node: {type(node).__name__}")


def evaluate_expression(expr: str) -> dict[str, Any]:
    """Safely evaluate a math/statistics expression using Python's AST."""
    normalized = _normalize_expression(expr)
    try:
        tree = ast.parse(normalized, mode="eval")
        result = _eval_node(tree)
        if isinstance(result, float):
            result = round(result, 6)
        return {
            "expression": expr,
            "normalized": normalized,
            "result": result,
            "success": True,
            "error": None,
        }
    except Exception as exc:
        return {
            "expression": expr,
            "normalized": normalized,
            "result": None,
            "success": False,
            "error": str(exc),
        }


def extract_math_expression(query: str) -> str | None:
    """Extract a calculable math or percentage expression from natural language, if present."""
    pct_match = _PERCENT_OF_RE.search(query)
    if pct_match:
        return pct_match.group(0)
    expr_match = _MATH_EXPR_RE.search(query)
    if expr_match:
        return expr_match.group(1)
    return None
