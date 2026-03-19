"""Reminder / alarm system backed by SQLite."""

import logging
import sqlite3
import time
from datetime import datetime

from paperpal.config import DATA_DIR
from paperpal.utils.time_parser import parse_time

logger = logging.getLogger(__name__)

_DB = DATA_DIR / "tasks.db"


class ReminderManager:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS reminders (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                due_at  REAL NOT NULL,
                fired   INTEGER DEFAULT 0,
                created REAL NOT NULL
            );
        """)
        self._conn.commit()

    def handle(self, args: str) -> str:
        args = args.strip()
        if not args or args.lower() == "list":
            return self._list()
        if args.lower() == "clear":
            return self._clear()
        return self._add(args)

    def _add(self, args: str) -> str:
        parts = args.split(None, 1)
        time_token = parts[0]
        rest = parts[1] if len(parts) > 1 else ""

        if time_token == "tomorrow" and rest:
            sub = rest.split(None, 1)
            due = parse_time(f"tomorrow {sub[0]}")
            if due and len(sub) > 1:
                message = sub[1]
            elif due:
                message = sub[0]
                due = parse_time("tomorrow")
            else:
                due = parse_time("tomorrow")
                message = rest
        else:
            due = parse_time(time_token)
            message = rest

        if not due:
            return f"Couldn't parse time '{time_token}'. Try: 2h, 30m, 1d, tomorrow 9am, friday"
        if not message:
            return "What should I remind you about?"

        self._conn.execute(
            "INSERT INTO reminders (message, due_at, created) VALUES (?,?,?)",
            (message, due.timestamp(), time.time()),
        )
        self._conn.commit()

        delta = due - datetime.now()
        if delta.days > 0:
            when = due.strftime("%b %d at %I:%M %p")
        else:
            h = int(delta.total_seconds() // 3600)
            m = int((delta.total_seconds() % 3600) // 60)
            when = f"{h}h {m}m from now" if h else f"{m}m from now"
        return f"Reminder set: \"{message}\" — {when}"

    def _list(self) -> str:
        rows = self._conn.execute(
            "SELECT message, due_at FROM reminders WHERE fired=0 ORDER BY due_at"
        ).fetchall()
        if not rows:
            return "No pending reminders."
        lines = ["Pending reminders:\n"]
        for r in rows:
            dt = datetime.fromtimestamp(r["due_at"]).strftime("%b %d %I:%M%p")
            lines.append(f"  - [{dt}] {r['message'][:60]}")
        return "\n".join(lines)

    def _clear(self) -> str:
        self._conn.execute("DELETE FROM reminders WHERE fired=0")
        self._conn.commit()
        return "All pending reminders cleared."

    def check_due(self) -> list[str]:
        """Return messages for reminders that are now due."""
        now = time.time()
        rows = self._conn.execute(
            "SELECT id, message FROM reminders WHERE due_at<=? AND fired=0", (now,)
        ).fetchall()
        fired: list[str] = []
        for r in rows:
            self._conn.execute("UPDATE reminders SET fired=1 WHERE id=?", (r["id"],))
            fired.append(f"Reminder: {r['message']}")
        if fired:
            self._conn.commit()
        return fired

    def close(self) -> None:
        self._conn.close()
