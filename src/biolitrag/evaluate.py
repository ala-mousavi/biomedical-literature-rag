"""Benchmark retrieval quality against manually curated relevant PMIDs.

Each benchmark line (JSONL) looks like:

    {"id": "q01", "question": "...", "pubmed_query": "optional override", "relevant_pmids": ["123", "456"]}

For every question the same PubMed candidate pool is retrieved once, then each
ranker orders that pool. Metrics are end-to-end: a relevant article that PubMed
never returned counts as a miss for every ranker. "Pool recall" reports that
upper bound separately, so retrieval errors and ranking errors can be told apart.
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable, Sequence

from biolitrag.pubmed import Article, PubMedClient
from biolitrag.query import to_pubmed_query

Ranker = Callable[[str, Sequence[Article]], list[str]]


def load_benchmark(path: str | Path) -> list[dict]:
    items = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        item = json.loads(line)
        if "question" not in item:
            raise ValueError(f"{path}:{line_no}: missing 'question'")
        item.setdefault("id", f"q{line_no:02d}")
        item["relevant_pmids"] = [str(p) for p in item.get("relevant_pmids", [])]
        items.append(item)
    return items


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(ranked[:k]) & relevant) / len(relevant)


def reciprocal_rank(ranked: Sequence[str], relevant: set[str]) -> float:
    for position, pmid in enumerate(ranked, start=1):
        if pmid in relevant:
            return 1.0 / position
    return 0.0


@dataclass
class RankerScores:
    recall: dict[int, list[float]] = field(default_factory=dict)
    rr: list[float] = field(default_factory=list)

    def mean_recall(self, k: int) -> float:
        values = self.recall.get(k, [])
        return sum(values) / len(values) if values else 0.0

    @property
    def mrr(self) -> float:
        return sum(self.rr) / len(self.rr) if self.rr else 0.0


@dataclass
class EvaluationResult:
    n_questions: int
    max_results: int
    ks: tuple[int, ...]
    pool_recall: float
    scores: dict[str, RankerScores]
    skipped: list[str]

    def to_markdown(self) -> str:
        header = "| Ranker | " + " | ".join(f"Recall@{k}" for k in self.ks) + " | MRR |"
        divider = "|---|" + "---|" * (len(self.ks) + 1)
        rows = [
            f"| {name} | " + " | ".join(f"{s.mean_recall(k):.3f}" for k in self.ks) + f" | {s.mrr:.3f} |"
            for name, s in self.scores.items()
        ]
        notes = [
            f"Questions evaluated: {self.n_questions}  ",
            f"PubMed candidate pool per question: {self.max_results}  ",
            f"Pool recall (upper bound for every ranker): {self.pool_recall:.3f}  ",
            f"Run date: {date.today().isoformat()}",
        ]
        if self.skipped:
            notes.append(f"\nSkipped (no relevant PMIDs annotated yet): {', '.join(self.skipped)}")
        return "\n".join([header, divider, *rows, "", *notes]) + "\n"


def candidate_pool(item: dict, client: PubMedClient, max_results: int) -> list[Article]:
    query = item.get("pubmed_query") or to_pubmed_query(item["question"])
    return client.fetch(client.search(query, max_results))


def evaluate(
    benchmark: Sequence[dict],
    client: PubMedClient,
    rankers: dict[str, Ranker],
    max_results: int = 50,
    ks: tuple[int, ...] = (1, 5, 10),
) -> EvaluationResult:
    scores = {name: RankerScores(recall={k: [] for k in ks}) for name in rankers}
    pool_recalls: list[float] = []
    skipped: list[str] = []

    for item in benchmark:
        relevant = set(item["relevant_pmids"])
        if not relevant:
            skipped.append(item["id"])
            continue
        pool = candidate_pool(item, client, max_results)
        pool_recalls.append(len({a.pmid for a in pool} & relevant) / len(relevant))
        for name, ranker in rankers.items():
            ranked = ranker(item["question"], pool)
            for k in ks:
                scores[name].recall[k].append(recall_at_k(ranked, relevant, k))
            scores[name].rr.append(reciprocal_rank(ranked, relevant))

    return EvaluationResult(
        n_questions=len(pool_recalls),
        max_results=max_results,
        ks=ks,
        pool_recall=sum(pool_recalls) / len(pool_recalls) if pool_recalls else 0.0,
        scores=scores,
        skipped=skipped,
    )


def write_candidates(benchmark: Sequence[dict], client: PubMedClient, path: str | Path, max_results: int = 50) -> None:
    """Write the candidate pool for each question to a Markdown file for manual relevance judgement."""
    lines = ["# Candidate articles for relevance annotation", ""]
    for item in benchmark:
        query = item.get("pubmed_query") or to_pubmed_query(item["question"])
        lines += [f"## {item['id']}: {item['question']}", f"PubMed query: `{query}`", ""]
        for article in candidate_pool(item, client, max_results):
            mark = "x" if article.pmid in item["relevant_pmids"] else " "
            title = " ".join(article.title.split())
            abstract = html.escape(" ".join(article.abstract.split()))
            lines.append(f"- [{mark}] **{article.pmid}** - {title} ({article.year}, {article.journal})")
            lines.append(f"  <details><summary>Abstract</summary>{abstract}</details>")
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


SECTION = re.compile(r"^## ([^:\s]+):")
CANDIDATE = re.compile(r"^- \[([ xX])\] \*\*(\d+)\*\*")


def read_annotations(path: str | Path) -> dict[str, dict[str, bool]]:
    """Read a candidates file as {question id: {PMID: ticked}}."""
    annotations: dict[str, dict[str, bool]] = {}
    current: dict[str, bool] | None = None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if match := SECTION.match(line):
            current = annotations.setdefault(match.group(1), {})
        elif current is not None and (match := CANDIDATE.match(line)):
            current[match.group(2)] = match.group(1) != " "
    return annotations


def apply_annotations(benchmark: Sequence[dict], annotations: dict[str, dict[str, bool]]) -> list[dict]:
    """Update relevant PMIDs from ticks, keeping PMIDs added by hand from outside the pool."""
    updated = []
    for item in benchmark:
        listed = annotations.get(item["id"], {})
        by_hand = [p for p in item["relevant_pmids"] if p not in listed]
        ticked = [p for p, is_relevant in listed.items() if is_relevant]
        updated.append({**item, "relevant_pmids": ticked + by_hand})
    return updated


def save_benchmark(benchmark: Sequence[dict], path: str | Path) -> None:
    lines = [json.dumps(item, ensure_ascii=False) for item in benchmark]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
