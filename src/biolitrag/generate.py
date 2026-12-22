"""Optional LLM synthesis, constrained to retrieved evidence, plus citation checking."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Iterable, Sequence

from biolitrag.pubmed import Article

# A bracketed citation, which may list several PMIDs ([PMID:1, 2]), or a bare "PMID: 1".
CITATION = re.compile(r"\[[^\]]*PMID[^\]]*\]|PMIDs?:?\s*\d+", re.IGNORECASE)

SYSTEM_PROMPT = "Answer carefully, cite PMIDs, and never invent evidence."


def build_prompt(question: str, ranked: Sequence[tuple[Article, float]]) -> str:
    evidence = [
        f"[PMID:{a.pmid}] {a.title} ({a.year}; {a.journal})\nAbstract: {a.abstract}"
        for a, _score in ranked
    ]
    return (
        "You are assisting with a biomedical literature review. Use ONLY the evidence below. "
        "If the evidence is insufficient, say so. Distinguish reported findings from interpretation. "
        "Do not give diagnosis or treatment advice. Cite every claim using [PMID:NUMBER].\n\n"
        f"QUESTION: {question}\n\nEVIDENCE:\n" + "\n\n".join(evidence)
    )


def generate_answer(prompt: str, model: str | None = None) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set. Run without --generate or configure .env.")
    try:
        from openai import OpenAI
    except ImportError as exc:  # pragma: no cover
        raise ImportError("openai is required for --generate. Install with: pip install -e \".[llm]\"") from exc

    client = OpenAI(api_key=api_key)
    result = client.chat.completions.create(
        model=model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        temperature=0.1,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
    )
    return result.choices[0].message.content or ""


def extract_pmids(answer: str) -> list[str]:
    """Return the PMIDs cited in an answer, in order and without duplicates."""
    pmids: list[str] = []
    for citation in CITATION.findall(answer):
        after_label = citation[citation.upper().index("PMID") :]
        pmids += re.findall(r"\d+", after_label)
    return list(dict.fromkeys(pmids))


@dataclass
class CitationReport:
    cited: list[str]
    unsupported: list[str]  # cited, but not among the retrieved evidence
    unused: list[str]  # retrieved, but never cited

    @property
    def ok(self) -> bool:
        return bool(self.cited) and not self.unsupported


def check_citations(answer: str, evidence_pmids: Iterable[str]) -> CitationReport:
    """Verify that every PMID cited in an answer was actually part of the evidence."""
    allowed = list(dict.fromkeys(evidence_pmids))
    cited = extract_pmids(answer)
    return CitationReport(
        cited=cited,
        unsupported=[p for p in cited if p not in allowed],
        unused=[p for p in allowed if p not in cited],
    )
