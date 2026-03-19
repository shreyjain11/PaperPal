"""On-demand arXiv search via the free Atom API."""

import logging
import xml.etree.ElementTree as ET

import requests

logger = logging.getLogger(__name__)

_NS = {"atom": "http://www.w3.org/2005/Atom"}


def handle(query: str) -> str:
    query = query.strip()
    if not query:
        return "Usage: arxiv <search query>"

    try:
        resp = requests.get(
            "http://export.arxiv.org/api/query",
            params={
                "search_query": f"all:{query}",
                "max_results": 5,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            },
            timeout=15,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        return f"arXiv search failed: {exc}"

    root = ET.fromstring(resp.text)
    entries = root.findall("atom:entry", _NS)
    if not entries:
        return f"No arXiv results for \"{query}\"."

    lines = [f"arXiv results for \"{query}\":\n"]
    for i, e in enumerate(entries, 1):
        title = (e.findtext("atom:title", "", _NS) or "").strip().replace("\n", " ")
        link = e.findtext("atom:id", "", _NS) or ""
        authors = e.findall("atom:author", _NS)
        names = ", ".join(a.findtext("atom:name", "", _NS) for a in authors[:2])
        if len(authors) > 2:
            names += " et al."
        published = (e.findtext("atom:published", "", _NS) or "")[:10]
        lines.append(f"{i}. {title}\n   {names} ({published})\n   {link}\n")
    return "\n".join(lines)
