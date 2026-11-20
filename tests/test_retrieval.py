from conftest import make_article

from biolitrag.pubmed import MISSING_ABSTRACT
from biolitrag.retrieval import rank_articles


def test_ranking_orders_by_similarity_and_skips_missing_abstracts(keyword_embedder):
    articles = [
        make_article("1", "LRRK2 kinase biology"),
        make_article("2", "GBA1 and Parkinson disease", "GBA1 carriers with Parkinson"),
        make_article("3", "GBA1 review", MISSING_ABSTRACT),
    ]
    ranked = rank_articles("GBA1 Parkinson", articles, keyword_embedder)
    assert [a.pmid for a, _ in ranked] == ["2", "1"]
    assert ranked[0][1] > ranked[1][1]


def test_top_k_and_empty_input(keyword_embedder):
    articles = [make_article(str(i), "GBA1") for i in range(5)]
    assert len(rank_articles("GBA1", articles, keyword_embedder, top_k=2)) == 2
    assert rank_articles("GBA1", [], keyword_embedder) == []
