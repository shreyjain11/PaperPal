"""Pomodoro focus timer with session tracking."""

import logging
import sqlite3
import threading
import time
from datetime import datetime, date

from paperpal.config import DATA_DIR, POMODORO_DEFAULT_MINUTES

logger = logging.getLogger(__name__)

_DB = DATA_DIR / "tasks.db"


class PomodoroManager:
    def __init__(self, on_fire: callable) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS pomo_sessions (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                date      TEXT NOT NULL,
                duration  INTEGER NOT NULL,
                completed INTEGER DEFAULT 0
            );
        """)
        self._conn.commit()
        self._timer: threading.Timer | None = None
        self._end_time: float = 0
        self._duration: int = 0
        self._on_fire = on_fire

    def handle(self, args: str) -> str:
        args = args.strip().lower()
        if args.startswith("start") or not args:
            rest = args.replace("start", "").strip()
            mins = int(rest) if rest.isdigit() else POMODORO_DEFAULT_MINUTES
            return self._start(mins)
        if args == "stop":
            return self._stop()
        if args == "status":
            return self._status()
        if args == "stats":
            return self._stats()
        rest = args
        mins = int(rest) if rest.isdigit() else POMODORO_DEFAULT_MINUTES
        return self._start(mins)

    def _start(self, minutes: int) -> str:
        if self._timer and self._timer.is_alive():
            return self._status() + "\nSay 'pomo stop' to cancel the current session first."
        self._duration = minutes
        self._end_time = time.time() + minutes * 60
        self._timer = threading.Timer(minutes * 60, self._fire)
        self._timer.daemon = True
        self._timer.start()
        return f"Focus session started: {minutes} minutes. Go!"

    def _fire(self) -> None:
        today = date.today().isoformat()
        self._conn.execute(
            "INSERT INTO pomo_sessions (date, duration, completed) VALUES (?,?,1)",
            (today, self._duration),
        )
        self._conn.commit()
        n = self._conn.execute(
            "SELECT COUNT(*) FROM pomo_sessions WHERE date=? AND completed=1", (today,)
        ).fetchone()[0]
        self._on_fire(f"Time's up! Take a 5 min break. You've done {n} sessions today.")

    def _stop(self) -> str:
        if self._timer and self._timer.is_alive():
            self._timer.cancel()
            self._timer = None
            return "Focus session cancelled."
        return "No active focus session."

    def _status(self) -> str:
        if not self._timer or not self._timer.is_alive():
            return "No active focus session. Say 'pomo start' to begin."
        remaining = max(0, self._end_time - time.time())
        mins = int(remaining // 60)
        secs = int(remaining % 60)
        return f"Focus session: {mins}m {secs}s remaining"

    def _stats(self) -> str:
        today = date.today().isoformat()
        today_n = self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(duration),0) FROM pomo_sessions WHERE date=? AND completed=1", (today,)
        ).fetchone()
        week_n = self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(duration),0) FROM pomo_sessions "
            "WHERE date >= date('now','-7 days') AND completed=1"
        ).fetchone()
        return (
            f"Pomodoro stats:\n"
            f"  Today: {today_n[0]} sessions ({today_n[1]} min)\n"
            f"  This week: {week_n[0]} sessions ({week_n[1]} min)"
        )

    def close(self) -> None:
        if self._timer and self._timer.is_alive():
            self._timer.cancel()
        self._conn.close()
