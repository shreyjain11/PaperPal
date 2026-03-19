"""LinUCB contextual bandit for paper recommendation."""

import json
import logging
from pathlib import Path

import numpy as np

from paperpal.config import BANDIT_ALPHA, DATA_DIR, EMBEDDING_DIM

logger = logging.getLogger(__name__)

_STATE_PATH = DATA_DIR / "bandit_state.json"

FEATURE_DIM: int = EMBEDDING_DIM + 5

REWARD_MAP: dict[str, float] = {
    "like": 1.0,
    "dislike": -1.0,
    "teach": 1.5,
    "skip": -0.2,
}


def paper_features(paper: dict, embedding: np.ndarray) -> np.ndarray:
    """Build a feature vector — embedding + 5 scaled metadata features in [0,1]."""
    citation_count = float(paper.get("citationCount", 0) or 0)
    norm_citations = min(np.log1p(citation_count) / 10.0, 1.0)

    pub_date = paper.get("publicationDate") or paper.get("publication_date")
    if pub_date:
        from datetime import datetime
        try:
            days_old = (datetime.utcnow() - datetime.strptime(pub_date, "%Y-%m-%d")).days
        except ValueError:
            days_old = 30
    else:
        days_old = 30
    norm_days = min(max(days_old, 0) / 365.0, 1.0)

    authors = paper.get("authors") or paper.get("authors_json")
    if isinstance(authors, str):
        authors = json.loads(authors)
    num_authors = float(len(authors)) if authors else 0.0
    norm_authors = min(num_authors / 20.0, 1.0)

    has_pdf = 1.0 if (paper.get("pdfUrl") or paper.get("pdf_url")) else 0.0
    topic_score = 1.0 if paper.get("matchedTopic") or paper.get("matched_topic") else 0.0

    meta = np.array([norm_citations, norm_days, norm_authors, has_pdf, topic_score], dtype=np.float32)
    return np.concatenate([embedding, meta])


class LinUCBBandit:
    """Shared-model LinUCB contextual bandit with numerical safeguards."""

    def __init__(self, alpha: float = BANDIT_ALPHA) -> None:
        self.d = FEATURE_DIM
        self.alpha = alpha
        self._reset()
        self._load_state()

    def _reset(self) -> None:
        self.A = np.eye(self.d, dtype=np.float64)
        self.A_inv = np.eye(self.d, dtype=np.float64)
        self.b = np.zeros(self.d, dtype=np.float64)

    def _is_valid(self) -> bool:
        return (
            np.all(np.isfinite(self.A))
            and np.all(np.isfinite(self.A_inv))
            and np.all(np.isfinite(self.b))
        )

    def _safe_recompute_inv(self) -> None:
        """Recompute A_inv from A; reset to identity if that also fails."""
        try:
            A_inv = np.linalg.inv(self.A)
            if np.all(np.isfinite(A_inv)):
                self.A_inv = A_inv
                return
        except np.linalg.LinAlgError:
            pass
        logger.warning("Bandit A is singular — resetting to identity")
        self._reset()

    def _ucb_score(self, x: np.ndarray) -> float:
        try:
            theta = self.A_inv @ self.b
            exploitation = float(theta @ x)
            xAx = float(x @ self.A_inv @ x)
            exploration = float(self.alpha * np.sqrt(max(0.0, xAx)))
            score = exploitation + exploration
            return score if np.isfinite(score) else 0.0
        except Exception:
            return 0.0

    def select_arms(self, candidates: list[dict], embeddings: np.ndarray, n: int) -> list[int]:
        if not self._is_valid():
            logger.warning("Bandit state corrupted, resetting")
            self._reset()

        scores: list[tuple[float, int]] = []
        for i, (paper, emb) in enumerate(zip(candidates, embeddings)):
            x = paper_features(paper, emb)
            scores.append((self._ucb_score(x), i))
        scores.sort(reverse=True)
        return [idx for _, idx in scores[:n]]

    def update(self, x: np.ndarray, reward: float) -> None:
        x = x.astype(np.float64)
        self.A += np.outer(x, x)
        self.b += reward * x

        Ax = self.A_inv @ x
        denom = 1.0 + float(x @ Ax)
        if abs(denom) < 1e-12:
            self._safe_recompute_inv()
        else:
            self.A_inv -= np.outer(Ax, Ax) / denom

        np.clip(self.A_inv, -1e6, 1e6, out=self.A_inv)

        if not self._is_valid():
            logger.warning("Bandit overflow after update, recomputing inverse")
            self._safe_recompute_inv()

    # ── persistence ────────────────────────────────────────────────────

    def _load_state(self) -> None:
        if not _STATE_PATH.exists():
            return
        try:
            data = json.loads(_STATE_PATH.read_text())
            A = np.array(data["A"], dtype=np.float64)
            b = np.array(data["b"], dtype=np.float64)
            if A.shape != (self.d, self.d) or b.shape != (self.d,):
                raise ValueError("dimension mismatch")
            if not (np.all(np.isfinite(A)) and np.all(np.isfinite(b))):
                raise ValueError("non-finite values in saved state")
            A_inv = np.linalg.inv(A)
            if not np.all(np.isfinite(A_inv)):
                raise ValueError("A_inv not finite after inversion")
            self.A, self.A_inv, self.b = A, A_inv, b
            logger.info("Loaded bandit state from %s", _STATE_PATH)
        except Exception as exc:
            logger.warning("Bandit state corrupted, resetting: %s", exc)
            self._reset()
            if _STATE_PATH.exists():
                _STATE_PATH.unlink()

    def save_state(self) -> None:
        if not self._is_valid():
            logger.warning("Skipping save — bandit state not finite")
            return
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        data = {"A": self.A.tolist(), "b": self.b.tolist()}
        _STATE_PATH.write_text(json.dumps(data))
