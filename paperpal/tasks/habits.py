"""Habit tracker with streaks backed by SQLite."""

import logging
import sqlite3
from datetime import date, datetime, timedelta

from paperpal.config import DATA_DIR

logger = logging.getLogger(__name__)

_DB = DATA_DIR / "tasks.db"


class HabitManager:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS habits (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                name    TEXT NOT NULL UNIQUE,
                created TEXT NOT NULL,
                active  INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS habit_logs (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id       INTEGER NOT NULL,
                completed_date TEXT NOT NULL,
                FOREIGN KEY (habit_id) REFERENCES habits(id),
                UNIQUE(habit_id, completed_date)
            );
        """)
        self._conn.commit()

    def handle(self, args: str) -> str:
        args = args.strip()
        if not args:
            return self._list()

        parts = args.split(None, 1)
        sub = parts[0].lower()
        name = parts[1].strip() if len(parts) > 1 else ""

        if sub == "add" and name:
            return self._add(name)
        if sub in ("done", "✅") and name:
            return self._done(name)
        if sub == "stats" and name:
            return self._stats(name)
        if sub == "remove" and name:
            return self._remove(name)
        return self._list()

    def _add(self, name: str) -> str:
        try:
            self._conn.execute(
                "INSERT INTO habits (name, created) VALUES (?,?)",
                (name.lower(), date.today().isoformat()),
            )
            self._conn.commit()
            return f"Habit '{name}' created! Say 'habit done {name}' to log it."
        except sqlite3.IntegrityError:
            return f"Habit '{name}' already exists."

    def _done(self, name: str) -> str:
        habit = self._conn.execute(
            "SELECT id, name FROM habits WHERE LOWER(name)=? AND active=1", (name.lower(),)
        ).fetchone()
        if not habit:
            return f"No active habit named '{name}'. Say 'habit add {name}' first."
        today = date.today().isoformat()
        try:
            self._conn.execute(
                "INSERT INTO habit_logs (habit_id, completed_date) VALUES (?,?)",
                (habit["id"], today),
            )
            self._conn.commit()
        except sqlite3.IntegrityError:
            return f"Already logged '{name}' today!"

        streak = self._streak(habit["id"])
        return f"'{name}' done! Current streak: {streak} days"

    def _streak(self, habit_id: int) -> int:
        rows = self._conn.execute(
            "SELECT completed_date FROM habit_logs WHERE habit_id=? ORDER BY completed_date DESC",
            (habit_id,),
        ).fetchall()
        if not rows:
            return 0
        streak = 0
        check_date = date.today()
        for r in rows:
            log_date = date.fromisoformat(r["completed_date"])
            if log_date == check_date:
                streak += 1
                check_date -= timedelta(days=1)
            elif log_date == check_date - timedelta(days=1):
                check_date = log_date
                streak += 1
                check_date -= timedelta(days=1)
            else:
                break
        return streak

    def _list(self) -> str:
        habits = self._conn.execute(
            "SELECT id, name FROM habits WHERE active=1 ORDER BY name"
        ).fetchall()
        if not habits:
            return "No habits tracked yet. Say 'habit add <name>' to start."

        today = date.today().isoformat()
        lines = ["Your habits:\n"]
        for h in habits:
            streak = self._streak(h["id"])
            done_today = self._conn.execute(
                "SELECT 1 FROM habit_logs WHERE habit_id=? AND completed_date=?",
                (h["id"], today),
            ).fetchone()
            check = " ✅" if done_today else ""
            lines.append(f"  - {h['name']}: {streak}-day streak{check}")
        return "\n".join(lines)

    def _stats(self, name: str) -> str:
        habit = self._conn.execute(
            "SELECT id, name, created FROM habits WHERE LOWER(name)=?", (name.lower(),)
        ).fetchone()
        if not habit:
            return f"No habit named '{name}'."

        total = self._conn.execute(
            "SELECT COUNT(*) FROM habit_logs WHERE habit_id=?", (habit["id"],)
        ).fetchone()[0]
        streak = self._streak(habit["id"])

        month_start = date.today().replace(day=1).isoformat()
        month_count = self._conn.execute(
            "SELECT COUNT(*) FROM habit_logs WHERE habit_id=? AND completed_date>=?",
            (habit["id"], month_start),
        ).fetchone()[0]
        days_in_month = date.today().day
        pct = int(month_count / days_in_month * 100) if days_in_month else 0

        return (
            f"Stats for '{habit['name']}':\n"
            f"  Current streak: {streak} days\n"
            f"  Total completions: {total}\n"
            f"  This month: {month_count}/{days_in_month} ({pct}%)\n"
            f"  Tracking since: {habit['created']}"
        )

    def _remove(self, name: str) -> str:
        self._conn.execute(
            "UPDATE habits SET active=0 WHERE LOWER(name)=?", (name.lower(),)
        )
        self._conn.commit()
        return f"Habit '{name}' deactivated."

    def close(self) -> None:
        self._conn.close()
