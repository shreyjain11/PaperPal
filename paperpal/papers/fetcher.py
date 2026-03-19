"""Fetch recent papers from the Semantic Scholar API."""

import logging
import time
from datetime import datetime, timedelta

import requests

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
_FIELDS = (
    "title,abstract,url,year,citationCount,authors,"
    "publicationDate,openAccessPdf,fieldsOfStudy"
)
_LIMIT = 20
_MAX_RETRIES = 3
_BACKOFF_BASE = 2.0  # seconds


def _date_range(days_back: int) -> str:
    end = datetime.utcnow().date()
    start = end - timedelta(days=days_back)
    return f"{start}:{end}"


def fetch_new_papers(topics: list[str], days_back: int = 3) -> list[dict]:
    """Fetch recent papers across all *topics*, deduplicated by paperId."""
    date_range = _date_range(days_back)
    seen_ids: set[str] = set()
    papers: list[dict] = []

    for topic in topics:
        params = {
            "query": topic,
            "fields": _FIELDS,
            "limit": _LIMIT,
            "publicationDateOrYear": date_range,
        }
        result = _get_with_retry(params)
        if result is None:
            continue

        for paper in result.get("data", []):
            pid = paper.get("paperId")
            if pid and pid not in seen_ids and paper.get("abstract"):
                seen_ids.add(pid)
                papers.append(_normalise(paper, topic))

        time.sleep(0.7)  # stay well under 100 req/min

    logger.info("Fetched %d unique papers across %d topics", len(papers), len(topics))
    return papers


def _get_with_retry(params: dict) -> dict | None:
    for attempt in range(_MAX_RETRIES):
        try:
            resp = requests.get(_BASE_URL, params=params, timeout=15)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429:
                wait = _BACKOFF_BASE ** (attempt + 1)
                logger.warning("Rate-limited, retrying in %.1fs", wait)
                time.sleep(wait)
                continue
            logger.warning("Semantic Scholar returned %d: %s", resp.status_code, resp.text[:200])
            return None
        except requests.RequestException as exc:
            logger.error("Request failed: %s", exc)
            time.sleep(_BACKOFF_BASE)
    return None


def _normalise(paper: dict, matched_topic: str) -> dict:
    """Flatten Semantic Scholar response into a clean dict."""
    authors = paper.get("authors") or []
    pdf_info = paper.get("openAccessPdf") or {}
    return {
        "paperId": paper["paperId"],
        "title": paper.get("title", ""),
        "abstract": paper.get("abstract", ""),
        "url": paper.get("url", ""),
        "year": paper.get("year"),
        "citationCount": paper.get("citationCount", 0) or 0,
        "authors": [a.get("name", "") for a in authors],
        "publicationDate": paper.get("publicationDate"),
        "pdfUrl": pdf_info.get("url"),
        "fieldsOfStudy": paper.get("fieldsOfStudy") or [],
        "matchedTopic": matched_topic,
    }
