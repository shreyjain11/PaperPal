"""Run small Python snippets in a sandboxed subprocess."""

import logging
import subprocess

from paperpal.utils.sanitizer import truncate

logger = logging.getLogger(__name__)

_PRELUDE = "import math, statistics, collections, itertools, functools\n"


def handle(code: str) -> str:
    code = code.strip()
    if not code:
        return "Usage: run <python code>\nExample: run print([x**2 for x in range(10)])"

    full = _PRELUDE + code
    try:
        result = subprocess.run(
            ["python3", "-c", full],
            capture_output=True,
            text=True,
            timeout=5,
        )
        output = result.stdout.strip()
        if result.returncode != 0:
            err = result.stderr.strip().splitlines()
            output = err[-1] if err else "Unknown error"
        if not output:
            output = "(no output)"
        return truncate(output, 500)
    except subprocess.TimeoutExpired:
        return "Code timed out (5 second limit)."
    except Exception as exc:
        logger.error("Code runner error: %s", exc)
        return f"Failed to run code: {exc}"
