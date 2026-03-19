"""Explain / define any concept via Ollama."""

import logging
from paperpal.config import OLLAMA_MODEL

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a concise technical tutor. Explain the following concept in 2-3 short "
    "paragraphs suitable for iMessage. Use simple language but be accurate. "
    "If it's a technical/ML concept, include a brief intuitive example."
)


def handle(concept: str) -> str:
    concept = concept.strip()
    if not concept:
        return "Usage: define <concept>\nExample: define attention mechanism"
    try:
        import ollama
        result = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": concept},
            ],
            options={"num_predict": 400},
        )
        return result["message"]["content"]
    except Exception as exc:
        logger.error("Ollama define error: %s", exc)
        return "Failed to explain — is Ollama running?"
