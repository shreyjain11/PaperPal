"""Read incoming iMessages from the local chat.db (read-only)."""

import logging
import os
import sqlite3
from pathlib import Path

from paperpal.config import IMESSAGE_CHAT_DB, MY_PHONE_NUMBER

logger = logging.getLogger(__name__)

_APPLE_EPOCH_OFFSET: int = 978307200
_NS_TO_S: float = 1e-9
_BOT_PREFIX = "[PaperPal]"

_permission_warned: bool = False


def _apple_ts_to_unix(apple_ns: int) -> float:
    return apple_ns * _NS_TO_S + _APPLE_EPOCH_OFFSET


def _extract_text_from_body(blob: bytes) -> str | None:
    """Extract plain text from a typedstream attributedBody blob."""
    if not blob:
        return None
    try:
        idx = blob.find(b"\x01+")
        if idx < 0:
            return None
        end = blob.find(b"\x86", idx + 2)
        if end < 0:
            return None
        length_start = idx + 2
        first = blob[length_start]
        if first < 0x80:
            text_offset = length_start + 1
        else:
            extra = first & 0x7F
            text_offset = length_start + 1 + extra
        return blob[text_offset:end].decode("utf-8", errors="replace").strip() or None
    except Exception:
        return None


def check_chat_db_access() -> tuple[bool, str]:
    db_path = Path(IMESSAGE_CHAT_DB).expanduser()
    if not db_path.exists():
        return False, f"chat.db not found at {db_path}"
    if not os.access(db_path, os.R_OK):
        app = "Cursor" if "cursor" in (os.environ.get("TERM_PROGRAM", "")).lower() else "Terminal"
        return False, (
            f"Permission denied reading chat.db. "
            f"Grant Full Disk Access to **{app}** in "
            f"System Settings → Privacy & Security → Full Disk Access, then restart {app}."
        )
    try:
        uri = f"file:{db_path}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.execute("SELECT COUNT(*) FROM message LIMIT 1")
        conn.close()
        return True, "chat.db is accessible"
    except sqlite3.OperationalError as exc:
        return False, f"chat.db exists but cannot be opened: {exc}"


def get_new_messages(since_timestamp: float) -> list[dict]:
    """Return user messages from the self-conversation since *since_timestamp*.

    Deduplication: only ``is_from_me = 1`` rows are returned (the canonical
    copy when texting yourself — the ``is_from_me = 0`` echo is dropped).
    Bot messages containing ``[PaperPal]`` are also filtered out.
    """
    global _permission_warned
    db_path = Path(IMESSAGE_CHAT_DB).expanduser()
    uri = f"file:{db_path}?mode=ro"
    apple_since = int((since_timestamp - _APPLE_EPOCH_OFFSET) / _NS_TO_S)

    query = """
        SELECT
            m.ROWID,
            m.text,
            m.attributedBody,
            m.date,
            m.is_from_me
        FROM message m
        JOIN chat_message_join cmj ON m.ROWID = cmj.message_id
        JOIN chat c              ON cmj.chat_id = c.ROWID
        WHERE c.chat_identifier = ?
          AND m.date > ?
          AND m.is_from_me = 1
          AND (m.text IS NOT NULL OR m.attributedBody IS NOT NULL)
        ORDER BY m.date ASC
    """

    messages: list[dict] = []
    try:
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        for row in conn.execute(query, (MY_PHONE_NUMBER, apple_since)):
            text = row["text"] or _extract_text_from_body(row["attributedBody"])
            if not text:
                continue
            if _BOT_PREFIX in text:
                continue
            messages.append({
                "rowid": row["ROWID"],
                "text": text,
                "timestamp": _apple_ts_to_unix(row["date"]),
                "is_from_me": True,
            })
        conn.close()
        _permission_warned = False
    except sqlite3.OperationalError as exc:
        if not _permission_warned:
            ok, detail = check_chat_db_access()
            logger.error("Cannot read chat.db: %s", detail)
            _permission_warned = True

    return messages
