"""Dense retrieval: rank abstracts by cosine similarity to the question."""
from __future__ import annotations

from functools import lru_cache
from typing import Protocol, Sequence

import numpy as np

from biolitrag.pubmed import Article

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
BIOMEDICAL_MODEL = "NeuML/pubmedbert-base-embeddings"


class Embedder(Protocol):
    def encode(self, texts: Sequence[str]) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    """Wraps a sentence-transformers model; the import is deferred so that the
    rest of the package (and the test suite) works without PyTorch installed."""

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "sentence-transformers is required for ranking. Install with: pip install -e \".[embeddings]\""
            ) from exc
        self.model_name = model_name
        self._model = SentenceTransformer(model_name)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        return np.asarray(self._model.encode(list(texts), show_progress_bar=False))


@lru_cache(maxsize=4)
def get_embedder(model_name: str = DEFAULT_MODEL) -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(model_name)


def _normalise(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms


def rank_articles(
    question: str,
    articles: Sequence[Article],
    embedder: Embedder,
    top_k: int | None = None,
) -> list[tuple[Article, float]]:
    """Rank articles that have an abstract by cosine similarity to the question."""
    usable = [a for a in articles if a.has_abstract]
    if not usable:
        return []
    vectors = _normalise(np.asarray(embedder.encode([question, *(a.searchable_text for a in usable)]), dtype=float))
    scores = vectors[1:] @ vectors[0]
    order = np.argsort(-scores, kind="stable")
    if top_k is not None:
        order = order[:top_k]
    return [(usable[int(i)], float(scores[int(i)])) for i in order]
