"""Note-taking with semantic search backed by SQLite + embeddings."""

import logging
import sqlite3
import time
from datetime import datetime

import numpy as np

from paperpal.config import DATA_DIR

logger = logging.getLogger(__name__)

_DB = DATA_DIR / "tasks.db"


class NoteManager:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS notes (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                text      TEXT NOT NULL,
                embedding BLOB,
                created   REAL NOT NULL
            );
        """)
        self._conn.commit()
        self._embedder = None

    def _get_embedder(self):
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer
            from paperpal.config import EMBEDDING_MODEL
            self._embedder = SentenceTransformer(EMBEDDING_MODEL)
        return self._embedder

    def handle_note(self, text: str) -> str:
        text = text.strip()
        if not text:
            return "Usage: note <your text>"

        embedding = None
        try:
            vec = self._get_embedder().encode(text, normalize_embeddings=True)
            embedding = vec.astype(np.float32).tobytes()
        except Exception:
            pass

        self._conn.execute(
            "INSERT INTO notes (text, embedding, created) VALUES (?,?,?)",
            (text, embedding, time.time()),
        )
        self._conn.commit()
        count = self._conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        return f"Note saved ({count} total)."

    def handle_notes(self, args: str) -> str:
        args = args.strip()
        if args.lower().startswith("search"):
            return self._search(args[6:].strip())
        return self._list()

    def _list(self, limit: int = 10) -> str:
        rows = self._conn.execute(
            "SELECT text, created FROM notes ORDER BY created DESC LIMIT ?", (limit,)
        ).fetchall()
        if not rows:
            return "No notes yet. Say 'note <text>' to save one."
        lines = ["Recent notes:\n"]
        for r in rows:
            dt = datetime.fromtimestamp(r["created"]).strftime("%b %d %I:%M%p")
            lines.append(f"  - [{dt}] {r['text'][:80]}")
        return "\n".join(lines)

    def _search(self, query: str) -> str:
        if not query:
            return "Usage: notes search <query>"
        try:
            q_vec = self._get_embedder().encode(query, normalize_embeddings=True).astype(np.float32)
        except Exception:
            return "Embedding model not available."

        rows = self._conn.execute(
            "SELECT text, embedding, created FROM notes WHERE embedding IS NOT NULL"
        ).fetchall()
        if not rows:
            return "No searchable notes."

        scored = []
        for r in rows:
            vec = np.frombuffer(r["embedding"], dtype=np.float32)
            scored.append((float(q_vec @ vec), r["text"], r["created"]))
        scored.sort(reverse=True)

        lines = [f"Notes matching \"{query}\":\n"]
        for score, text, created in scored[:5]:
            dt = datetime.fromtimestamp(created).strftime("%b %d")
            lines.append(f"  - [{dt}] {text[:80]} ({score:.2f})")
        return "\n".join(lines)

    def close(self) -> None:
        self._conn.close()
