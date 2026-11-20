"""Turn a natural-language question into a PubMed search string.

PubMed's search engine works best with key terms. A full sentence such as
"What is known about GBA1 variants in Parkinson disease?" adds words like
"what", "known" and "about", which can drag in irrelevant records. This module
keeps the informative terms and leaves explicit PubMed syntax untouched.
"""
from __future__ import annotations

import re

STOPWORDS = {
    "a", "about", "among", "an", "and", "any", "are", "at", "be", "been", "being", "between",
    "by", "can", "could", "current", "currently", "did", "do", "does", "for", "from", "how",
    "in", "into", "is", "it", "its", "known", "may", "me", "might", "of", "on", "or", "please",
    "should", "tell", "than", "that", "the", "there", "these", "this", "those", "to", "was",
    "were", "what", "what's", "when", "where", "which", "who", "whom", "why", "with", "would",
}

# Field tags such as [MeSH Terms], boolean operators in capitals, or quoted phrases.
PUBMED_SYNTAX = re.compile(r"\[[A-Za-z ]+\]|\b(?:AND|OR|NOT)\b|\"")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-.'/]*")


def to_pubmed_query(question: str) -> str:
    """Return a keyword query for PubMed; explicit PubMed syntax is passed through."""
    question = question.strip()
    if PUBMED_SYNTAX.search(question):
        return question
    terms = []
    for token in TOKEN.findall(question):
        token = token.rstrip(".'")
        if token and token.lower() not in STOPWORDS:
            terms.append(token)
    return " ".join(terms) or question
