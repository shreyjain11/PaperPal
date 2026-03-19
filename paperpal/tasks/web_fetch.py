"""Fetch and read a webpage's content."""

import logging
import requests
from paperpal.utils.sanitizer import truncate

logger = logging.getLogger(__name__)


def handle(args: str) -> str:
    parts = args.strip().split()
    if not parts:
        return "Usage: fetch <url> [full]"

    url = parts[0]
    full = len(parts) > 1 and parts[-1].lower() == "full"

    if not url.startswith("http"):
        return "Please provide a full URL starting with http:// or https://"

    if url.lower().endswith(".pdf"):
        return "PDF parsing isn't supported yet. For arXiv papers, try: arxiv <query>"

    try:
        resp = requests.get(url, timeout=15, headers={"User-Agent": "PaperPal/1.0"})
        resp.raise_for_status()
    except requests.RequestException as exc:
        return f"Failed to fetch: {exc}"

    from bs4 import BeautifulSoup
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)

    if len(text) < 30:
        return "Couldn't extract meaningful text from that page."

    if full:
        return truncate(text, 3000)
    return truncate(text, 1000)
