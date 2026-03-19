"""Customizable morning briefing compiled from multiple sources."""

import logging
import sqlite3
import time
from datetime import datetime

from paperpal.config import DATA_DIR, OLLAMA_MODEL

logger = logging.getLogger(__name__)

_DB = DATA_DIR / "tasks.db"


class BriefingManager:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS config_kv (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
        """)
        self._conn.commit()

    def handle(self, args: str) -> str:
        args = args.strip().lower()
        if args.startswith("set "):
            return self._set_time(args[4:].strip())
        return self.compile_briefing()

    def get_briefing_time(self) -> str | None:
        row = self._conn.execute(
            "SELECT value FROM config_kv WHERE key='briefing_time'"
        ).fetchone()
        return row[0] if row else None

    def _set_time(self, time_str: str) -> str:
        from paperpal.utils.time_parser import _parse_clock
        clock = _parse_clock(time_str)
        if not clock:
            return f"Couldn't parse time '{time_str}'. Try: 8am, 7:30am, 09:00"
        h, m = clock
        val = f"{h:02d}:{m:02d}"
        self._conn.execute(
            "INSERT OR REPLACE INTO config_kv (key, value) VALUES ('briefing_time', ?)",
            (val,),
        )
        self._conn.commit()
        return f"Briefing time set to {val}. I'll send one every day."

    def compile_briefing(self) -> str:
        sections: list[str] = [f"Good morning! Here's your briefing for {datetime.now().strftime('%A, %b %d')}:\n"]

        from paperpal.tasks.weather import _current
        from paperpal.config import DEFAULT_CITY
        try:
            sections.append(_current(DEFAULT_CITY))
        except Exception:
            sections.append("(weather unavailable)")

        try:
            rows = self._conn.execute(
                "SELECT message, due_at FROM reminders WHERE fired=0 AND due_at < ? ORDER BY due_at",
                (time.time() + 86400,),
            ).fetchall()
            if rows:
                lines = ["\nToday's reminders:"]
                for r in rows:
                    dt = datetime.fromtimestamp(r[1]).strftime("%I:%M%p")
                    lines.append(f"  - [{dt}] {r[0][:60]}")
                sections.append("\n".join(lines))
        except Exception:
            pass

        try:
            rows = self._conn.execute(
                "SELECT h.name, COUNT(hl.id) as streak FROM habits h "
                "LEFT JOIN habit_logs hl ON h.id=hl.habit_id "
                "WHERE h.active=1 GROUP BY h.id ORDER BY h.name"
            ).fetchall()
            if rows:
                lines = ["\nHabit streaks:"]
                for r in rows:
                    lines.append(f"  - {r[0]}: {r[1]} total completions")
                sections.append("\n".join(lines))
        except Exception:
            pass

        try:
            import ollama
            fact = ollama.chat(
                model=OLLAMA_MODEL,
                messages=[{"role": "user", "content": "Give me one interesting science or ML fact in 1-2 sentences."}],
                options={"num_predict": 80},
            )
            sections.append(f"\nFun fact: {fact['message']['content']}")
        except Exception:
            pass

        return "\n".join(sections)

    def close(self) -> None:
        self._conn.close()
