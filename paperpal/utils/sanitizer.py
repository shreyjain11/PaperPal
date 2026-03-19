"""Input sanitization and safe math evaluation."""

import math
import re

_SAFE_NAMES: dict[str, object] = {
    "sqrt": math.sqrt, "log": math.log, "log10": math.log10, "log2": math.log2,
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "pi": math.pi, "e": math.e, "tau": math.tau,
    "abs": abs, "round": round, "pow": pow, "min": min, "max": max,
    "ceil": math.ceil, "floor": math.floor, "factorial": math.factorial,
}

_FORBIDDEN = re.compile(r"(import|exec|eval|open|os\b|sys\b|__|compile|globals|locals|getattr|setattr)", re.I)


def safe_eval(expr: str) -> str:
    """Evaluate a math expression safely. Returns result string or error."""
    expr = expr.strip()
    if _FORBIDDEN.search(expr):
        return "Expression rejected for safety."
    try:
        result = eval(expr, {"__builtins__": {}}, _SAFE_NAMES)  # noqa: S307
        if isinstance(result, float) and result == int(result) and abs(result) < 1e15:
            return str(int(result))
        return str(result)
    except Exception as exc:
        return f"Error: {exc}"


def truncate(text: str, max_len: int = 500) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 15] + "… [truncated]"
