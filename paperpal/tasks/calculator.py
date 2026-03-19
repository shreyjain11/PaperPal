"""Safe math calculator using sandboxed eval."""

from paperpal.utils.sanitizer import safe_eval


def handle(expr: str) -> str:
    expr = expr.strip()
    if not expr:
        return "Usage: calc <expression>\nExample: calc 2^10 + 15*3"
    expr = expr.replace("^", "**")
    result = safe_eval(expr)
    return f"{expr} = {result}"
