"""PubMed access through NCBI E-utilities, with an on-disk cache for reproducibility."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import requests

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PUBMED_URL = "https://pubmed.ncbi.nlm.nih.gov/{}/"
TOOL_NAME = "biolitrag"
MISSING_ABSTRACT = "Abstract unavailable."
FETCH_BATCH = 200


@dataclass(frozen=True)
class Article:
    pmid: str
    title: str
    abstract: str
    year: str
    journal: str
    authors: str

    @property
    def url(self) -> str:
        return PUBMED_URL.format(self.pmid)

    @property
    def has_abstract(self) -> bool:
        return self.abstract != MISSING_ABSTRACT

    @property
    def searchable_text(self) -> str:
        return f"{self.title}. {self.abstract}".strip()


def parse_pubmed_xml(xml_text: str) -> list[Article]:
    """Parse an efetch XML response into Article records."""
    root = ET.fromstring(xml_text)
    articles: list[Article] = []
    for node in root.findall(".//PubmedArticle"):
        pmid = (node.findtext(".//MedlineCitation/PMID") or "").strip()
        title_node = node.find(".//ArticleTitle")
        title = "".join(title_node.itertext()).strip() if title_node is not None else "Title unavailable"

        parts = []
        for item in node.findall(".//Abstract/AbstractText"):
            text = "".join(item.itertext()).strip()
            if text:
                label = item.attrib.get("Label")
                parts.append(f"{label}: {text}" if label else text)
        abstract = " ".join(parts) or MISSING_ABSTRACT

        raw_year = node.findtext(".//PubDate/Year") or node.findtext(".//PubDate/MedlineDate") or ""
        match = re.search(r"\d{4}", raw_year)
        year = match.group(0) if match else "n.d."

        journal = node.findtext(".//Journal/Title") or "Journal unavailable"

        names = []
        author_nodes = node.findall(".//AuthorList/Author")
        for author in author_nodes[:6]:
            collective = author.findtext("CollectiveName")
            fore = author.findtext("ForeName") or ""
            last = author.findtext("LastName") or ""
            name = collective or " ".join(x for x in (fore, last) if x)
            if name:
                names.append(name)
        if len(author_nodes) > 6:
            names.append("et al.")

        articles.append(Article(pmid, title, abstract, year, journal, ", ".join(names)))
    return articles


class PubMedClient:
    """Small E-utilities client that respects NCBI usage guidelines.

    Responses are cached on disk so that a benchmark run can be repeated on
    exactly the same retrieved literature.
    """

    def __init__(
        self,
        email: str | None = None,
        api_key: str | None = None,
        cache_dir: str | Path | None = ".cache/pubmed",
        session: requests.Session | None = None,
    ) -> None:
        self.email = email or os.getenv("NCBI_EMAIL") or None
        self.api_key = api_key or os.getenv("NCBI_API_KEY") or None
        self.delay = 0.11 if self.api_key else 0.34  # 10 vs 3 requests/second
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.session = session or requests.Session()

    def _get(self, endpoint: str, params: dict) -> str:
        cache_file = None
        if self.cache_dir is not None:
            key = hashlib.sha256(json.dumps([endpoint, params], sort_keys=True).encode()).hexdigest()
            cache_file = self.cache_dir / f"{key}.txt"
            if cache_file.exists():
                return cache_file.read_text(encoding="utf-8")

        request_params = {**params, "tool": TOOL_NAME}
        if self.email:
            request_params["email"] = self.email
        if self.api_key:
            request_params["api_key"] = self.api_key

        response = self.session.get(f"{EUTILS}/{endpoint}", params=request_params, timeout=30)
        response.raise_for_status()
        time.sleep(self.delay)

        if cache_file is not None:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(response.text, encoding="utf-8")
        return response.text

    def search(self, query: str, max_results: int = 20) -> list[str]:
        """Return PMIDs for a query, in PubMed's own relevance order."""
        text = self._get(
            "esearch.fcgi",
            {"db": "pubmed", "term": query, "retmax": max_results, "retmode": "json", "sort": "relevance"},
        )
        return json.loads(text).get("esearchresult", {}).get("idlist", [])

    def fetch(self, pmids: Iterable[str]) -> list[Article]:
        """Fetch articles, returned in the same order as the PMIDs given."""
        ids = list(dict.fromkeys(pmids))
        by_pmid: dict[str, Article] = {}
        for start in range(0, len(ids), FETCH_BATCH):
            batch = ids[start : start + FETCH_BATCH]
            text = self._get("efetch.fcgi", {"db": "pubmed", "id": ",".join(batch), "retmode": "xml"})
            for article in parse_pubmed_xml(text):
                by_pmid[article.pmid] = article
        return [by_pmid[p] for p in ids if p in by_pmid]
