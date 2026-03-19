"""Translation via Ollama (no external API)."""

import logging
import re
from paperpal.config import OLLAMA_MODEL

logger = logging.getLogger(__name__)

_TO_RE = re.compile(r"^to\s+(?P<lang>\w+):\s*(?P<text>.+)$", re.IGNORECASE | re.DOTALL)


def handle(args: str) -> str:
    args = args.strip()
    if not args:
        return "Usage: translate <text> OR translate to spanish: <text>"

    m = _TO_RE.match(args)
    if m:
        lang = m.group("lang")
        text = m.group("text")
        prompt = f"Translate the following to {lang}. Reply with ONLY the translation:\n\n{text}"
    else:
        text = args
        prompt = f"Detect the language and translate to English. Reply with ONLY the translation:\n\n{text}"

    try:
        import ollama
        result = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": "You are a translator. Reply with ONLY the translation, nothing else."},
                {"role": "user", "content": prompt},
            ],
            options={"num_predict": 300},
        )
        return result["message"]["content"]
    except Exception as exc:
        logger.error("Ollama translate error: %s", exc)
        return "Failed to translate — is Ollama running?"
