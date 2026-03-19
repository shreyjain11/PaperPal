"""Command router — parses messages and dispatches to task handlers."""

import re

# Order matters: more specific prefixes first, catch-alls last
_PREFIX_MAP: list[tuple[tuple[str, ...], str]] = [
    # Papers (fetch/digest first since "fetch" was the original command)
    (("fetch", "digest", "papers"), "digest"),
    (("teach",), "teach"),
    (("like", "👍"), "like"),
    (("dislike", "👎"), "dislike"),
    (("topics",), "topics"),
    (("arxiv",), "arxiv"),
    # Tools
    (("remind", "reminders"), "remind"),
    (("summarize", "sum"), "summarize"),
    (("read",), "web_fetch"),
    (("weather", "w"), "weather"),
    (("news",), "news"),
    (("calc", "math"), "calc"),
    (("=",), "calc"),
    (("run", "py"), "run"),
    (("translate", "tr"), "translate"),
    (("time",), "time"),
    # Learn
    (("define", "whatis", "explain"), "define"),
    (("flash", "quiz", "fc"), "flash"),
    (("notes",), "notes"),
    (("note",), "note"),
    # Track
    (("habit", "habits", "streak"), "habit"),
    (("pomo", "focus"), "pomo"),
    (("briefing", "morning"), "briefing"),
    # Search (last because "search" is generic)
    (("search",), "arxiv"),
    # Mode
    (("help",), "help"),
    (("stop", "pause", "quiet"), "stop"),
    (("start", "resume", "unpause"), "start"),
]

_ADD_TOPIC_RE = re.compile(r"^add\s+topic:\s*(?P<topic>.+)$", re.IGNORECASE)


def dispatch(text: str) -> tuple[str, str]:
    """Parse *text* and return ``(command_name, args_string)``.

    Returns ``("chat", text)`` if no command prefix matches.
    """
    stripped = text.strip()

    at = _ADD_TOPIC_RE.match(stripped)
    if at:
        return "add_topic", at.group("topic").strip()

    if stripped.startswith("="):
        return "calc", stripped[1:].strip()

    first_word = stripped.split(None, 1)[0].lower() if stripped else ""
    rest = stripped.split(None, 1)[1] if " " in stripped else ""

    for prefixes, cmd in _PREFIX_MAP:
        if first_word in prefixes:
            return cmd, rest

    lower = stripped.lower()
    if lower in ("stop conversation", "start conversation"):
        return lower.split()[0], ""

    return "chat", stripped
