from pathlib import Path

import numpy as np
import pytest

from biolitrag.pubmed import Article

FIXTURES = Path(__file__).parent / "fixtures"


class KeywordEmbedder:
    """Deterministic stand-in for a sentence-transformers model: one dimension per vocabulary word."""

    def __init__(self, vocabulary):
        self.vocabulary = [w.lower() for w in vocabulary]

    def encode(self, texts):
        return np.array([[t.lower().count(w) for w in self.vocabulary] for t in texts], dtype=float)


def make_article(pmid, title, abstract="An abstract."):
    return Article(pmid, title, abstract, "2024", "Journal", "A Author")


@pytest.fixture
def efetch_xml():
    return (FIXTURES / "efetch_sample.xml").read_text(encoding="utf-8")


@pytest.fixture
def keyword_embedder():
    return KeywordEmbedder(["gba1", "lrrk2", "parkinson", "exome"])
