"""Summarize a URL using requests + BeautifulSoup + Ollama."""

import logging
import requests
from paperpal.config import OLLAMA_MODEL

logger = logging.getLogger(__name__)


def handle(url: str) -> str:
    url = url.strip()
    if not url.startswith("http"):
        return "Usage: summarize <url>"
    try:
        resp = requests.get(url, timeout=15, headers={"User-Agent": "PaperPal/1.0"})
        resp.raise_for_status()
    except requests.RequestException as exc:
        return f"Failed to fetch URL: {exc}"

    from bs4 import BeautifulSoup
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)[:3000]

    if len(text) < 50:
        return "Couldn't extract enough text from that page."

    try:
        import ollama
        result = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": "Summarize this article in 3-4 concise bullet points suitable for iMessage."},
                {"role": "user", "content": text},
            ],
            options={"num_predict": 400},
        )
        return result["message"]["content"]
    except Exception as exc:
        logger.error("Ollama summarize error: %s", exc)
        return "Failed to summarize — is Ollama running?"
