# Biomedical Literature RAG

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Citation-aware retrieval over PubMed abstracts, with a pilot benchmark for measuring how well it finds the right papers in clinical genetics.**

Most retrieval-augmented generation (RAG) demos show that a pipeline *runs*. This project is also built to measure whether it *retrieves the right evidence*, by comparing PubMed's own ranking with general-purpose and biomedical embedding models on questions about Parkinson disease genetics (GBA1 and its pseudogene, LRRK2, PRKN, variant interpretation).

> **Benchmark status:** pilot results are available for 5 of 14 questions, with labels reviewed by the author. See [Results](#results).

> **Scope:** a research-literature exploration tool. It is not a clinical decision-support system and does not diagnose or recommend treatment. Always verify claims against the original article.

## What it does

- **Query rewriting:** turns a natural-language question into a keyword query that PubMed handles well. Explicit PubMed syntax (`[MeSH Terms]`, `AND`, quotes) is passed through unchanged.
- **Retrieval:** searches PubMed through NCBI E-utilities, following NCBI usage guidelines (tool/email identification, rate limits, optional API key).
- **Semantic ranking:** re-ranks abstracts by cosine similarity using a [sentence-transformers](https://www.sbert.net/) model that runs locally.
- **Grounded synthesis (optional):** an LLM answers using *only* the retrieved abstracts and cites each claim as `[PMID:…]`.
- **Citation check:** every PMID in the LLM answer is verified against the retrieved evidence, and invented or out-of-context citations are flagged.
- **Reproducibility:** PubMed responses are cached on disk, so a benchmark can be re-run on exactly the same literature.
- **Evaluation:** Recall@k, MRR and pool recall, for a benchmark with 5 of 14 questions labelled so far (see [`eval/`](eval/)).

## Architecture

```text
Question ──► Query rewriting ──► PubMed E-utilities (esearch + efetch, cached)
                                          │
                                          ▼
                               Candidate abstracts (pool)
                                          │
                                          ▼
                     Embedding-based ranking (MiniLM / PubMedBERT)
                                          │
                     ┌────────────────────┴────────────────────┐
                     ▼                                         ▼
            Evidence-only output                 LLM synthesis with [PMID] citations
            (default, no API key)                              │
                                                               ▼
                                                     Citation verification
```

## Installation

Python 3.10+.

```bash
cd biomedical-literature-rag
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[all]"
cp .env.example .env               # then add NCBI_EMAIL (and optionally keys)
```

Optional extras: `.[embeddings]` for ranking, `.[llm]` for synthesis, `.[dev]` for tests.

## Usage

Retrieve and rank evidence (no API key needed):

```bash
biolitrag ask "What is known about GBA1 variants in Parkinson disease?" --top-k 5
```

Use a biomedical embedding model instead:

```bash
biolitrag ask "How does GBAP1 complicate GBA1 variant calling?" --model NeuML/pubmedbert-base-embeddings
```

Add an LLM-written synthesis with a citation check (requires `OPENAI_API_KEY` in `.env`):

```bash
biolitrag ask "Are GBA1 variants associated with dementia with Lewy bodies?" --generate
```

`python -m biolitrag …` works as well.

## Evaluation

The benchmark in [`eval/benchmark.jsonl`](eval/benchmark.jsonl) contains 14 questions from Parkinson disease genetics. Relevance labels reviewed by the author are available for q01, q02, q03, q04 and q14; the other questions are not labelled yet. See [`eval/README.md`](eval/README.md) for the protocol.

```bash
biolitrag candidates      # export candidate pools for annotation
biolitrag annotate        # save the ticked papers into eval/benchmark.jsonl
biolitrag evaluate        # compare rankers -> eval/results.md
```

Three rankers are compared on the same candidate pool:

| Ranker | Description |
|---|---|
| PubMed relevance order | PubMed's own Best Match ranking (baseline) |
| all-MiniLM-L6-v2 | General-purpose sentence embedding model |
| pubmedbert-base-embeddings | Embedding model trained on biomedical text |

### Results

| Ranker | Recall@1 | Recall@5 | Recall@10 | MRR |
|---|---|---|---|---|
| PubMed relevance order | 0.009 | 0.114 | 0.329 | 0.473 |
| all-MiniLM-L6-v2 | 0.070 | 0.160 | 0.446 | 0.820 |
| pubmedbert-base-embeddings | 0.037 | 0.198 | 0.418 | 0.722 |

This is a small pilot, so read it with care:

- It covers 5 questions (q01, q02, q03, q04, q14), with labels reviewed by one person.
- On average, both embedding models ranked relevant papers higher than PubMed's order. There is no clear winner between the two models.
- Pool recall is 1.000 by design, because the labels were chosen from the same PubMed pool.
- Recall@10 cannot reach 1.0 here: q01 and q03 each have more than 20 relevant papers, which puts the ceiling at about 0.77.

The run details are in [`eval/results.md`](eval/results.md). Running `biolitrag evaluate` overwrites that file.

## Project structure

```text
biomedical-literature-rag/
├── src/biolitrag/
│   ├── pubmed.py       # E-utilities client, XML parsing, cache
│   ├── query.py        # question -> PubMed query
│   ├── retrieval.py    # embedding-based ranking
│   ├── generate.py     # grounded prompt, LLM call, citation check
│   ├── evaluate.py     # benchmark metrics (Recall@k, MRR, pool recall)
│   └── cli.py          # `biolitrag ask | candidates | annotate | evaluate`
├── eval/               # benchmark questions, annotation protocol, results
├── tests/              # offline tests (fixtures and fake embedder; no network, no models)
├── .github/workflows/  # CI: tests on Python 3.10 and 3.12
└── pyproject.toml
```

## Testing

```bash
pip install -e ".[dev]"
pytest
```

The tests run offline. PubMed responses are simulated with an XML fixture, and the embedding model is replaced by a deterministic stand-in. CI therefore runs in seconds without downloading PyTorch or models.

## Limitations

- Abstracts only, not full text. Similarity is not a measure of evidence quality.
- The relevance labels cover 5 of 14 questions, are based on abstracts and were reviewed by one person.
- Automatic keyword queries can be too narrow: PubMed looks for all the terms, so a long question may return few or no articles. Explicit PubMed syntax avoids this.
- PubMed results change over time; the cache and the run date in `results.md` make runs traceable.
- LLM summaries can still misstate findings even when citations are valid. The citation check verifies *which* papers are cited, not *what* is claimed about them.
- Never use private, identifiable or confidential patient data with this tool.

## Roadmap

- Label the remaining 9 benchmark questions, and add a second annotator
- Broaden automatic queries when PubMed returns few articles
- Hybrid retrieval (BM25 + embeddings) and a cross-encoder re-ranker
- Claim-level faithfulness check of LLM answers against the cited abstracts
- Filters for article type (e.g. meta-analysis, cohort study) and publication date
- Small Streamlit interface

## Author

**Ala Mousavi**, MSc student in Molecular Biology and Genetics (Digital Biology), University of Pavia.
Interests: bioinformatics, clinical genomics and applied LLMs for biomedical research.
