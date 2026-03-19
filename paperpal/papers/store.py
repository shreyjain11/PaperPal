"""Paper metadata store (SQLite) + vector index (FAISS)."""

import json
import logging
import sqlite3
import time
from pathlib import Path

import faiss
import numpy as np

from paperpal.config import DATA_DIR, EMBEDDING_DIM

logger = logging.getLogger(__name__)

_DB_PATH = DATA_DIR / "papers.db"
_INDEX_PATH = DATA_DIR / "faiss_index.bin"


class PaperStore:
    """Manages paper metadata in SQLite and vectors in a FAISS flat-IP index."""

    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(_DB_PATH))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.row_factory = sqlite3.Row
        self._create_tables()
        self._index = self._load_or_create_index()
        self._id_map: list[str] = self._load_id_map()

    def _create_tables(self) -> None:
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS papers (
                paperId        TEXT PRIMARY KEY,
                title          TEXT NOT NULL,
                abstract       TEXT,
                url            TEXT,
                authors_json   TEXT,
                citation_count INTEGER DEFAULT 0,
                publication_date TEXT,
                pdf_url        TEXT,
                fields_of_study_json TEXT,
                matched_topic  TEXT,
                embedding_blob BLOB,
                added_date     REAL
            );
            CREATE TABLE IF NOT EXISTS interactions (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                paperId   TEXT NOT NULL,
                action    TEXT NOT NULL,
                timestamp REAL NOT NULL,
                FOREIGN KEY (paperId) REFERENCES papers(paperId)
            );
        """)
        self._conn.commit()

    def _load_or_create_index(self) -> faiss.IndexFlatIP:
        if _INDEX_PATH.exists():
            logger.info("Loading FAISS index from %s", _INDEX_PATH)
            return faiss.read_index(str(_INDEX_PATH))
        return faiss.IndexFlatIP(EMBEDDING_DIM)

    def _load_id_map(self) -> list[str]:
        rows = self._conn.execute(
            "SELECT paperId FROM papers WHERE embedding_blob IS NOT NULL ORDER BY rowid"
        ).fetchall()
        return [r["paperId"] for r in rows]

    # ── mutations ──────────────────────────────────────────────────────

    def add_papers(self, papers: list[dict], embeddings: np.ndarray) -> int:
        """Insert papers + embeddings. Returns number of newly added papers."""
        added = 0
        for paper, vec in zip(papers, embeddings):
            pid = paper["paperId"]
            if self._conn.execute("SELECT 1 FROM papers WHERE paperId=?", (pid,)).fetchone():
                continue
            self._conn.execute(
                """INSERT INTO papers
                   (paperId,title,abstract,url,authors_json,citation_count,
                    publication_date,pdf_url,fields_of_study_json,matched_topic,
                    embedding_blob,added_date)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    pid,
                    paper["title"],
                    paper.get("abstract", ""),
                    paper.get("url", ""),
                    json.dumps(paper.get("authors", [])),
                    paper.get("citationCount", 0),
                    paper.get("publicationDate"),
                    paper.get("pdfUrl"),
                    json.dumps(paper.get("fieldsOfStudy", [])),
                    paper.get("matchedTopic"),
                    vec.tobytes(),
                    time.time(),
                ),
            )
            self._index.add(vec.reshape(1, -1))
            self._id_map.append(pid)
            added += 1
        self._conn.commit()
        logger.info("Added %d new papers (store total: %d)", added, self._index.ntotal)
        return added

    def log_interaction(self, paper_id: str, action: str) -> None:
        self._conn.execute(
            "INSERT INTO interactions (paperId, action, timestamp) VALUES (?,?,?)",
            (paper_id, action, time.time()),
        )
        self._conn.commit()

    # ── queries ────────────────────────────────────────────────────────

    def get_paper_by_id(self, paper_id: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM papers WHERE paperId=?", (paper_id,)).fetchone()
        return dict(row) if row else None

    def search_similar(self, query_vec: np.ndarray, k: int = 10) -> list[dict]:
        """Return the *k* most similar papers by cosine similarity."""
        if self._index.ntotal == 0:
            return []
        k = min(k, self._index.ntotal)
        scores, indices = self._index.search(query_vec.reshape(1, -1), k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._id_map):
                continue
            paper = self.get_paper_by_id(self._id_map[idx])
            if paper:
                paper["similarity"] = float(score)
                results.append(paper)
        return results

    def get_recent_papers(self, limit: int = 50) -> list[dict]:
        """Return the most recently added papers."""
        rows = self._conn.execute(
            "SELECT * FROM papers ORDER BY added_date DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_user_history(self, limit: int = 100) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM interactions ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_unrated_papers(self, limit: int = 50) -> list[dict]:
        rows = self._conn.execute(
            """SELECT p.* FROM papers p
               LEFT JOIN interactions i ON p.paperId = i.paperId
               WHERE i.id IS NULL
               ORDER BY p.added_date DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ── persistence ────────────────────────────────────────────────────

    def save(self) -> None:
        faiss.write_index(self._index, str(_INDEX_PATH))
        logger.info("FAISS index saved (%d vectors)", self._index.ntotal)

    def close(self) -> None:
        self.save()
        self._conn.close()
