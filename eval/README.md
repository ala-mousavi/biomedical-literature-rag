# Retrieval benchmark

`benchmark.jsonl` holds 14 questions from clinical genetics of Parkinson disease
(GBA1 and its pseudogene, LRRK2, PRKN, variant interpretation, sequencing methods).
Each question will be paired with the PMIDs judged relevant by the annotator.

**Status:** the labels for q01, q02, q03, q04 and q14 have been reviewed by the author. `relevant_pmids` is empty for the questions not labelled yet.

Questions with a `pubmed_query` field use that search instead of the automatic one, which returned too few articles for them.

## Annotation protocol

1. Export the candidate pool that PubMed returns for each question:

   ```bash
   biolitrag candidates --max-results 50
   ```

   This writes `eval/candidates.md` (not committed), with each abstract in a
   collapsible block. It will not overwrite an existing file unless `--force` is given.

2. For every question, read the titles (and abstracts where needed) and tick an
   article (`- [x]`) as **relevant** only if its abstract directly addresses the question.
   Background or tangential papers are not relevant.

3. Save the ticked PMIDs into `relevant_pmids` in `benchmark.jsonl`:

   ```bash
   biolitrag annotate
   ```

   Relevant papers that PubMed did not return may also be added to
   `benchmark.jsonl` by hand; `annotate` keeps them. They count as
   misses for every ranker and lower the reported pool recall.

4. Run the benchmark with the same `--max-results` value used for annotation:

   ```bash
   biolitrag evaluate --max-results 50
   ```

   Results are written to `eval/results.md`. PubMed responses are cached in
   `.cache/pubmed/`, so re-runs use exactly the same literature.

## Relevance criteria

An article counts as relevant if its abstract:

| Question | Criterion |
|---|---|
| q01 | reports the overall share of GBA1 carriers among patients with Parkinson disease |
| q02 | compares Parkinson disease risk between severe and mild GBA1 variants |
| q03 | reports whether GBA1 status is linked to cognitive decline or dementia in patients with Parkinson disease |
| q04 | shows how the pseudogene interferes with GBA1 variant detection by short-read sequencing |
| q14 | reports a result in patients with Parkinson disease of a treatment that targets glucocerebrosidase or its pathway |

Articles without an abstract are not labelled, because the embedding models do not rank them.

## Metrics

- **Recall@k**: share of the relevant PMIDs found in the top *k* results.
- **MRR** (mean reciprocal rank): 1 / rank of the first relevant result, averaged over questions.
- **Pool recall**: share of the relevant PMIDs that PubMed returned at all, which is the ceiling for every ranker.

## Known limitations

- The labels were reviewed by one person. There is no second annotator or agreement score.
- Relevance is judged on abstracts, not full texts.
- PubMed indexing changes over time, so record the run date (written automatically into `results.md`).
