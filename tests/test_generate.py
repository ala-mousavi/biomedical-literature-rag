from conftest import make_article

from biolitrag.generate import build_prompt, check_citations


def test_prompt_contains_evidence_citation_and_safety_rules():
    prompt = build_prompt("What is known?", [(make_article("12345", "A title"), 0.81)])
    assert "[PMID:12345]" in prompt
    assert "Use ONLY the evidence below" in prompt
    assert "Do not give diagnosis or treatment advice" in prompt


def test_citation_check_flags_pmids_outside_the_evidence():
    answer = "GBA1 raises risk [PMID:111]. Another claim [PMID: 999]. Again [PMID:111]."
    report = check_citations(answer, ["111", "222"])
    assert report.cited == ["111", "999"]
    assert report.unsupported == ["999"]
    assert report.unused == ["222"]
    assert not report.ok


def test_citation_check_passes_when_all_citations_are_supported():
    assert check_citations("Claim [PMID:111].", ["111"]).ok
    assert not check_citations("No citations at all.", ["111"]).ok
