"""Embed papers using sentence-transformers (all-MiniLM-L6-v2)."""

import logging

import numpy as np
from sentence_transformers import SentenceTransformer

from paperpal.config import EMBEDDING_MODEL

logger = logging.getLogger(__name__)

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    """Lazy-load the embedding model (singleton)."""
    global _model
    if _model is None:
        logger.info("Loading embedding model '%s' …", EMBEDDING_MODEL)
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def embed_paper(paper: dict) -> np.ndarray:
    """Return a normalised 384-dim embedding for a single paper."""
    text = f"{paper['title']}. {paper.get('abstract', '')}"
    vec = _get_model().encode(text, normalize_embeddings=True)
    return vec.astype(np.float32)


def embed_batch(papers: list[dict]) -> np.ndarray:
    """Return (N, 384) array of normalised embeddings for a list of papers."""
    texts = [f"{p['title']}. {p.get('abstract', '')}" for p in papers]
    vecs = _get_model().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return vecs.astype(np.float32)
