import json

from conftest import make_article

from biolitrag.evaluate import evaluate, load_benchmark, recall_at_k, reciprocal_rank


def test_metrics():
    ranked = ["a", "b", "c", "d"]
    assert recall_at_k(ranked, {"b", "z"}, 1) == 0.0
    assert recall_at_k(ranked, {"b", "z"}, 2) == 0.5
    assert reciprocal_rank(ranked, {"c"}) == 1 / 3
    assert reciprocal_rank(ranked, {"z"}) == 0.0


def test_load_benchmark_normalises_pmids(tmp_path):
    path = tmp_path / "b.jsonl"
    path.write_text(json.dumps({"id": "q1", "question": "Q?", "relevant_pmids": [123]}) + "\n\n")
    assert load_benchmark(path) == [{"id": "q1", "question": "Q?", "relevant_pmids": ["123"]}]


class FakeClient:
    def __init__(self, pool):
        self.pool = pool

    def search(self, query, max_results):
        return [a.pmid for a in self.pool][:max_results]

    def fetch(self, pmids):
        return [a for a in self.pool if a.pmid in pmids]


def test_evaluate_compares_rankers_and_skips_unannotated():
    pool = [make_article("1", "x"), make_article("2", "y"), make_article("3", "z")]
    benchmark = [
        {"id": "q1", "question": "Q", "relevant_pmids": ["3", "404"]},
        {"id": "q2", "question": "Q", "relevant_pmids": []},
    ]
    rankers = {
        "forward": lambda q, p: [a.pmid for a in p],
        "reverse": lambda q, p: [a.pmid for a in reversed(p)],
    }
    result = evaluate(benchmark, FakeClient(pool), rankers, max_results=3, ks=(1, 3))

    assert result.n_questions == 1
    assert result.skipped == ["q2"]
    assert result.pool_recall == 0.5  # PMID 404 was never returned
    assert result.scores["reverse"].mean_recall(1) == 0.5
    assert result.scores["forward"].mean_recall(1) == 0.0
    assert result.scores["forward"].mrr == 1 / 3
    assert "| reverse | 0.500 | 0.500 | 1.000 |" in result.to_markdown()
