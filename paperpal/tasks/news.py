"""News headlines from free RSS feeds — no API key needed."""

import logging
import time
import xml.etree.ElementTree as ET

import requests

from paperpal.config import NEWS_FEEDS, RSS_CACHE_MINUTES

logger = logging.getLogger(__name__)

_cache: dict[str, tuple[float, list[dict]]] = {}


def _fetch_feed(url: str) -> list[dict]:
    now = time.time()
    if url in _cache:
        ts, items = _cache[url]
        if now - ts < RSS_CACHE_MINUTES * 60:
            return items

    try:
        resp = requests.get(url, timeout=10, headers={"User-Agent": "PaperPal/1.0"})
        resp.raise_for_status()
    except requests.RequestException:
        return _cache.get(url, (0, []))[1]

    items: list[dict] = []
    try:
        root = ET.fromstring(resp.text)
        # RSS 2.0 format
        for item in root.findall(".//item")[:10]:
            items.append({
                "title": (item.findtext("title") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
            })
        # Atom format fallback
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns)[:10]:
                link_el = entry.find("atom:link", ns)
                items.append({
                    "title": (entry.findtext("atom:title", "", ns) or "").strip(),
                    "link": link_el.get("href", "") if link_el is not None else "",
                })
    except ET.ParseError:
        pass

    _cache[url] = (now, items)
    return items


def handle(args: str) -> str:
    args = args.strip().lower()

    if args in NEWS_FEEDS:
        feeds = {args: NEWS_FEEDS[args]}
    elif args:
        matches = {k: v for k, v in NEWS_FEEDS.items() if args in k}
        feeds = matches if matches else NEWS_FEEDS
    else:
        feeds = NEWS_FEEDS

    all_items: list[tuple[str, dict]] = []
    for source, url in feeds.items():
        for item in _fetch_feed(url)[:3]:
            all_items.append((source, item))

    if not all_items:
        return "Couldn't fetch any news right now."

    lines = ["Latest headlines:\n"]
    for i, (source, item) in enumerate(all_items[:8], 1):
        lines.append(f"{i}. [{source}] {item['title']}\n   {item['link']}")
    return "\n".join(lines)
