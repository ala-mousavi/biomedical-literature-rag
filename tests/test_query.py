from biolitrag.query import to_pubmed_query


def test_question_words_are_removed():
    assert to_pubmed_query("What is known about GBA1 variants in Parkinson disease?") == "GBA1 variants Parkinson disease"


def test_variant_notation_and_hyphens_are_kept():
    assert to_pubmed_query("Is p.N370S in GBA1 linked to early-onset disease?") == "p.N370S GBA1 linked early-onset disease"


def test_explicit_pubmed_syntax_is_untouched():
    query = '"GBA1"[Title] AND parkinson*'
    assert to_pubmed_query(query) == query


def test_falls_back_to_original_text():
    assert to_pubmed_query("what is it?") == "what is it?"
