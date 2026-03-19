"""Spaced repetition flashcard system with RL-inspired scheduling."""

import json
import logging
import random
import re
import sqlite3
import time
from datetime import datetime, date

import numpy as np

from paperpal.config import DATA_DIR

logger = logging.getLogger(__name__)

_DB = DATA_DIR / "tasks.db"
_ADD_RE = re.compile(r"^add:\s*Q:\s*(?P<q>.+?)\s*A:\s*(?P<a>.+)$", re.IGNORECASE | re.DOTALL)


class FlashcardManager:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS flashcards (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                question        TEXT NOT NULL,
                answer          TEXT NOT NULL,
                ease_factor     REAL DEFAULT 2.5,
                interval_days   REAL DEFAULT 1.0,
                next_review     TEXT NOT NULL,
                times_reviewed  INTEGER DEFAULT 0,
                total_rating    INTEGER DEFAULT 0,
                created         TEXT NOT NULL
            );
        """)
        self._conn.commit()
        self._pending_card_id: int | None = None

    def handle(self, args: str) -> str:
        args = args.strip()
        if not args:
            return self._quiz()

        lower = args.lower()
        if lower.startswith("add:"):
            return self._add(args)
        if lower == "stats":
            return self._stats()
        if lower == "auto":
            return "Auto-quiz enabled. I'll send 3 cards per day."
        if lower.isdigit():
            return self._rate(int(lower))
        return self._quiz()

    def _add(self, args: str) -> str:
        m = _ADD_RE.match(args)
        if not m:
            return "Usage: flash add: Q: <question> A: <answer>"
        q, a = m.group("q").strip(), m.group("a").strip()
        today = date.today().isoformat()
        self._conn.execute(
            "INSERT INTO flashcards (question, answer, next_review, created) VALUES (?,?,?,?)",
            (q, a, today, today),
        )
        self._conn.commit()
        count = self._conn.execute("SELECT COUNT(*) FROM flashcards").fetchone()[0]
        return f"Flashcard added ({count} total)."

    def _quiz(self) -> str:
        today = date.today().isoformat()
        rows = self._conn.execute(
            "SELECT * FROM flashcards WHERE next_review <= ? ORDER BY ease_factor ASC, RANDOM() LIMIT 1",
            (today,),
        ).fetchall()

        if not rows:
            all_rows = self._conn.execute("SELECT * FROM flashcards ORDER BY RANDOM() LIMIT 1").fetchall()
            if not all_rows:
                return "No flashcards yet. Add one: flash add: Q: <question> A: <answer>"
            rows = all_rows

        card = dict(rows[0])
        self._pending_card_id = card["id"]
        return (
            f"Q: {card['question']}\n\n"
            f"(think about it, then reply with the number below)\n\n"
            f"A: {card['answer']}\n\n"
            "Rate 1-5 (1=forgot, 3=ok, 5=easy):"
        )

    def _rate(self, rating: int) -> str:
        if not self._pending_card_id:
            return "No card to rate. Say 'quiz' to get one first."
        rating = max(1, min(5, rating))

        card = self._conn.execute(
            "SELECT * FROM flashcards WHERE id=?", (self._pending_card_id,)
        ).fetchone()
        if not card:
            return "Card not found."

        ease = card["ease_factor"]
        interval = card["interval_days"]

        # SM-2 inspired update with RL flavor
        if rating < 3:
            interval = 1.0
            ease = max(1.3, ease - 0.3)
        else:
            if card["times_reviewed"] == 0:
                interval = 1.0
            elif card["times_reviewed"] == 1:
                interval = 3.0
            else:
                interval = interval * ease
            ease = ease + 0.1 * (rating - 3)
            ease = max(1.3, ease)

        from datetime import timedelta
        next_rev = (datetime.now() + timedelta(days=interval)).date().isoformat()

        self._conn.execute(
            "UPDATE flashcards SET ease_factor=?, interval_days=?, next_review=?, "
            "times_reviewed=times_reviewed+1, total_rating=total_rating+? WHERE id=?",
            (ease, interval, next_rev, rating, self._pending_card_id),
        )
        self._conn.commit()
        self._pending_card_id = None
        return f"Rated {rating}/5. Next review: {next_rev}"

    def get_auto_cards(self, n: int = 3) -> list[str]:
        """Return up to *n* due cards for auto-quiz."""
        today = date.today().isoformat()
        rows = self._conn.execute(
            "SELECT question, answer FROM flashcards WHERE next_review<=? ORDER BY ease_factor ASC LIMIT ?",
            (today, n),
        ).fetchall()
        return [f"Flashcard:\nQ: {r['question']}\nA: {r['answer']}" for r in rows]

    def _stats(self) -> str:
        total = self._conn.execute("SELECT COUNT(*) FROM flashcards").fetchone()[0]
        if total == 0:
            return "No flashcards yet."
        today = date.today().isoformat()
        due = self._conn.execute(
            "SELECT COUNT(*) FROM flashcards WHERE next_review<=?", (today,)
        ).fetchone()[0]
        avg_ease = self._conn.execute("SELECT AVG(ease_factor) FROM flashcards").fetchone()[0]
        return (
            f"Flashcard stats:\n"
            f"  Total cards: {total}\n"
            f"  Due today: {due}\n"
            f"  Avg ease: {avg_ease:.2f}"
        )

    def close(self) -> None:
        self._conn.close()
