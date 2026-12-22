# Retrieval benchmark

`benchmark.jsonl` holds 14 questions from clinical genetics of Parkinson disease
(GBA1 and its pseudogene, LRRK2, PRKN, variant interpretation, sequencing methods).
Each question will be paired with the PMIDs judged relevant by the annotator.

**Status:** annotation has not been completed; `relevant_pmids` is empty for questions still to be annotated.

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

## Metrics

- **Recall@k**: share of the relevant PMIDs found in the top *k* results.
- **MRR** (mean reciprocal rank): 1 / rank of the first relevant result, averaged over questions.
- **Pool recall**: share of the relevant PMIDs that PubMed returned at all, which is the ceiling for every ranker.

## Known limitations

- The annotations will come from a single person. A second annotator and an agreement score would make them stronger.
- Relevance is judged on abstracts, not full texts.
- PubMed indexing changes over time, so record the run date (written automatically into `results.md`).
