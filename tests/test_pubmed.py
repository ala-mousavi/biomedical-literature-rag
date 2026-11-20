import json

from biolitrag.pubmed import MISSING_ABSTRACT, PubMedClient, parse_pubmed_xml


def test_parse_structured_abstract_and_inline_markup(efetch_xml):
    first, _ = parse_pubmed_xml(efetch_xml)
    assert first.pmid == "90000001"
    assert first.title == "GBA1 variants in a synthetic Parkinson cohort"
    assert first.abstract == "BACKGROUND: Background text. RESULTS: Results text."
    assert first.year == "2021"
    assert first.authors == "Anna Rossi, Synthetic Consortium"
    assert first.url == "https://pubmed.ncbi.nlm.nih.gov/90000001/"


def test_parse_missing_abstract_medline_date_and_long_author_list(efetch_xml):
    _, second = parse_pubmed_xml(efetch_xml)
    assert second.abstract == MISSING_ABSTRACT
    assert not second.has_abstract
    assert second.year == "2019"
    assert second.authors.endswith("et al.")
    assert second.authors.count(",") == 6  # six names plus "et al."


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append((url, params))
        return FakeResponse(self.responses[url.rsplit("/", 1)[-1]])


def test_client_sends_tool_and_email_and_uses_cache(tmp_path, efetch_xml):
    session = FakeSession({
        "esearch.fcgi": json.dumps({"esearchresult": {"idlist": ["90000002", "90000001"]}}),
        "efetch.fcgi": efetch_xml,
    })
    client = PubMedClient(email="me@example.org", api_key=None, cache_dir=tmp_path, session=session)
    client.delay = 0

    pmids = client.search("GBA1 Parkinson", 10)
    articles = client.fetch(pmids)

    assert [a.pmid for a in articles] == ["90000002", "90000001"]  # PubMed order preserved
    assert session.calls[0][1]["tool"] == "biolitrag"
    assert session.calls[0][1]["email"] == "me@example.org"

    client.search("GBA1 Parkinson", 10)
    assert len(session.calls) == 2  # the repeated search was served from the cache
