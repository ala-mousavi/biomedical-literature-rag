# Retrieval benchmark results

| Ranker | Recall@1 | Recall@5 | Recall@10 | MRR |
|---|---|---|---|---|
| PubMed relevance order | 0.009 | 0.114 | 0.329 | 0.473 |
| all-MiniLM-L6-v2 | 0.070 | 0.160 | 0.446 | 0.820 |
| pubmedbert-base-embeddings | 0.037 | 0.198 | 0.418 | 0.722 |

Questions evaluated: 5  
PubMed candidate pool per question: 50  
Pool recall (upper bound for every ranker): 1.000  
Run date: 2026-12-22

Skipped (no relevant PMIDs annotated yet): q06, q07, q08, q09, q10, q11, q12, q13, q15

## How to read this

This is a small pilot, so read it with care:

- It covers 5 questions (q01, q02, q03, q04, q14), with labels reviewed by one person.
- On average, both embedding models ranked relevant papers higher than PubMed's order. There is no clear winner between the two models.
- Pool recall is 1.000 by design, because the labels were chosen from the same PubMed pool.
- Recall@10 cannot reach 1.0 here: q01 and q03 each have more than 20 relevant papers, which puts the ceiling at about 0.77.
