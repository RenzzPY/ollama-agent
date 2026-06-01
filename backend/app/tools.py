"""Tool definitions exposed to the agent.

Each tool has:
  - a JSON schema (Ollama / OpenAI "tools" format) used to tell the model how to call it
  - a Python implementation registered in TOOL_IMPLEMENTATIONS

Tools are intentionally small, safe, and dependency-free so the project runs
fully locally with no external services.
"""

from __future__ import annotations

import ast
import operator
import os
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from .config import settings

# ---------------------------------------------------------------------------
# calculator
# ---------------------------------------------------------------------------

_ALLOWED_BINOPS: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_ALLOWED_UNARYOPS: dict[type, Callable[[Any], Any]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _safe_eval(node: ast.AST) -> float:
    """Recursively evaluate a math-only AST. Raises ValueError on anything unsafe."""
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError("Only numeric constants are allowed")
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
        return _ALLOWED_BINOPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARYOPS:
        return _ALLOWED_UNARYOPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported expression")


def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression, e.g. '2 * (3 + 4) ** 2'."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _safe_eval(tree)
    except ZeroDivisionError:
        return "Error: division by zero"
    except Exception as exc:  # noqa: BLE001 - surface a readable error to the model
        return f"Error: could not evaluate expression ({exc})"
    # Render integers without a trailing .0
    if result == int(result):
        return str(int(result))
    return str(result)


# ---------------------------------------------------------------------------
# current_datetime
# ---------------------------------------------------------------------------


def current_datetime(_: str = "") -> str:
    """Return the current UTC date and time in ISO 8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


# ---------------------------------------------------------------------------
# read_file (sandboxed to settings.files_root)
# ---------------------------------------------------------------------------


def _resolve_in_root(path: str) -> str:
    root = os.path.abspath(settings.files_root)
    os.makedirs(root, exist_ok=True)
    candidate = os.path.abspath(os.path.join(root, path))
    if not (candidate == root or candidate.startswith(root + os.sep)):
        raise ValueError("Access denied: path is outside the allowed workspace")
    return candidate


def read_file(path: str) -> str:
    """Read a UTF-8 text file from the sandboxed workspace directory."""
    try:
        full = _resolve_in_root(path)
        if not os.path.isfile(full):
            return f"Error: file not found: {path}"
        with open(full, encoding="utf-8", errors="replace") as fh:
            content = fh.read(20_000)
        return content if content else "(file is empty)"
    except Exception as exc:  # noqa: BLE001
        return f"Error: {exc}"


def list_files(path: str = ".") -> str:
    """List files and directories inside the sandboxed workspace directory."""
    try:
        full = _resolve_in_root(path)
        if not os.path.isdir(full):
            return f"Error: not a directory: {path}"
        entries = sorted(os.listdir(full))
        if not entries:
            return "(empty directory)"
        lines = []
        for name in entries:
            kind = "dir " if os.path.isdir(os.path.join(full, name)) else "file"
            lines.append(f"[{kind}] {name}")
        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001
        return f"Error: {exc}"


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

TOOL_IMPLEMENTATIONS: dict[str, Callable[..., str]] = {
    "calculator": calculator,
    "current_datetime": current_datetime,
    "read_file": read_file,
    "list_files": list_files,
}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate a basic arithmetic expression and return the result.",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "Arithmetic expression, e.g. '2 * (3 + 4)'",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "current_datetime",
            "description": "Get the current UTC date and time.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file from the local workspace directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path inside the workspace, e.g. 'notes.txt'",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in the local workspace directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path inside the workspace (default '.')",
                    }
                },
            },
        },
    },
]


def run_tool(name: str, arguments: dict[str, Any]) -> str:
    """Dispatch a tool call by name with keyword arguments."""
    impl = TOOL_IMPLEMENTATIONS.get(name)
    if impl is None:
        return f"Error: unknown tool '{name}'"
    try:
        return impl(**arguments)
    except TypeError as exc:
        return f"Error: invalid arguments for {name}: {exc}"
