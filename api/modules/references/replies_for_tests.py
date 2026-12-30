"""Small replies in the shape that the suppliers really sent on 29 December 2026, cut down by hand.
Two works are real. The rest is invented, and so are all the DOIs that start with 10.5555."""

import json
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from modules.references.crossref import Crossref
from modules.references.openalex import OpenAlex
from modules.references.semantic_scholar import SemanticScholar
from modules.references.suppliers import Supplier
from modules.references.web import Reply

OPENALEX, CROSSREF, SCHOLAR = (
    "api.openalex.org",
    "api.crossref.org",
    "api.semanticscholar.org",
)
Json = dict[str, Any]
CAN_BE_CHOSEN = {
    *("abstract", "URL", "resource", "member", "posted", "score", "created", "degree"),
    *("update-policy", "short-title", "license", "ISSN", "container-title", "issued"),
    *("update-to", "issue", "prefix", "approved", "indexed", "article-number", "accepted"),
    *("author", "clinical-trial-number", "group-title", "DOI", "is-referenced-by-count"),
    *("updated-by", "event", "chair", "standards-body", "original-title", "funder"),
    *("translator", "published", "archive", "published-print", "alternative-id", "subject"),
    *("subtitle", "published-online", "publisher-location", "content-domain", "reference"),
    *("title", "link", "type", "publisher", "volume", "references-count", "ISBN", "issn-type"),
    *("assertion", "deposited", "page", "contributor", "content-created"),
    *("short-container-title", "relation", "editor"),
}
"""What Crossref lets a search choose. It refuses the whole search for any other field."""


def openalex(
    id: str, doi: str | None, title: str, year: int, names: list[str], **more: Any
) -> Json:
    return {
        "id": f"https://openalex.org/{id}",
        "doi": f"https://doi.org/{doi}" if doi else None,
        "title": title,
        "publication_year": year,
        "type": "article",
        "authorships": [
            {
                "author": {"id": "https://openalex.org/A1", "display_name": n, "type": None},
                "raw_author_name": n,
                "countries": ["TZ"],
            }
            for n in names
        ],
        "primary_location": None,
        "best_oa_location": None,
        "biblio": {"volume": None, "issue": None, "first_page": None, "last_page": None},
        "is_retracted": False,
        "is_pulled": False,
        "abstract_inverted_index": None,
        **more,
    }


def crossref(
    doi: str, title: str, year: int | None, names: list[tuple[str, str]], **more: Any
) -> Json:
    return {
        "DOI": doi,
        "type": "journal-article",
        "title": [title],
        "author": [{"given": g, "family": f, "sequence": "first"} for g, f in names],
        "issued": {"date-parts": [[year]]},
        **more,
    }


DEEP = "10.1038/nature14539"
DEEP_OPENALEX = openalex(
    "W2919115771",
    DEEP,
    "Deep learning",
    2015,
    ["Yann LeCun", "Yoshua Bengio", "Geoffrey E. Hinton"],
    type="review",
    primary_location={
        "landing_page_url": "https://doi.org/10.1038/nature14539",
        "pdf_url": None,
        "source": {
            "display_name": "Nature",
            "type": "journal",
            "host_organization_name": "Nature Portfolio",
        },
    },
    best_oa_location={
        "landing_page_url": "https://hal.science/hal-04206682",
        "pdf_url": "https://hal.science/hal-04206682v1/file/Lecun2015.pdf",
        "source": {"display_name": "HAL", "type": "repository"},
    },
    biblio={"volume": "521", "issue": "7553", "first_page": "436", "last_page": "444"},
    abstract_inverted_index={"Deep": [0, 3], "learning": [1], "works.": [2]},
)
DEEP_CROSSREF = crossref(
    DEEP,
    "Deep learning",
    2015,
    [("Yann", "LeCun"), ("Yoshua", "Bengio"), ("Geoffrey", "Hinton")],
    volume="521",
    issue="7553",
    page="436-444",
    publisher="Springer Science and Business Media LLC",
    **{
        "container-title": ["Nature"],
        "published-print": {"date-parts": [[2015, 5, 28]]},
        "abstract": "<jats:p>The publisher keeps the right to this.</jats:p>",
    },
)
DEEP_SCHOLAR: Json = {
    "paperId": "a4cec122a08216fe8a3bc19b22e78fbaea096256",
    "externalIds": {"DOI": "10.1038/NATURE14539", "PubMed": "26017442"},
    "title": "Deep Learning",
    "venue": "Nature",
    "year": 2015,
    "authors": [{"authorId": "1", "name": n} for n in ("Yann LeCun", "Yoshua Bengio", "G. Hinton")],
    "publicationTypes": ["JournalArticle", "Review"],
    "openAccessPdf": {"url": "", "status": None},
    "journal": {"name": "Nature", "pages": "436-444", "volume": "521"},
}

ILEAL = "10.1016/s0140-6736(97)11096-0"
_ILEAL_TITLE = (
    "RETRACTED: Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive "
    "developmental disorder in children"
)
ILEAL_CROSSREF = crossref(
    ILEAL,
    _ILEAL_TITLE,
    1998,
    [("AJ", "Wakefield"), ("SH", "Murch")],
    volume="351",
    issue="9103",
    page="637-641",
    **{
        "container-title": ["The Lancet"],
        "updated-by": [
            {"DOI": "10.1016/s0140-6736(04)15715-2", "type": "correction"},
            {"DOI": "10.1016/s0140-6736(10)60175-4", "type": "retraction"},
        ],
    },
)
ILEAL_OPENALEX = openalex(
    "W2117847125",
    ILEAL,
    _ILEAL_TITLE,
    1998,
    ["Andrew J. Wakefield", "Simon H Murch"],
    is_retracted=True,
    is_pulled=True,
)


class World:
    """All three suppliers, with these works in them. `wrong` makes one answer something else."""

    def __init__(
        self,
        openalex: list[Json] | None = None,
        crossref: list[Json] | None = None,
        scholar: list[Json] | None = None,
        wrong: Mapping[str, Reply | Exception] | None = None,
    ) -> None:
        self.works = {
            OPENALEX: openalex or [],
            CROSSREF: crossref or [],
            SCHOLAR: scholar or [],
        }
        self.wrong = dict(wrong or {})
        self.asked: list[tuple[str, Mapping[str, str]]] = []

    @property
    def suppliers(self) -> list[Supplier]:
        return [OpenAlex(self.ask), Crossref(self.ask), SemanticScholar(self.ask)]

    def ask(self, url: str, headers: Mapping[str, str], seconds: float) -> Reply:
        self.asked.append((url, headers))
        parts = urlsplit(url)
        host = parts.netloc
        if problem := self.wrong.get(host):
            if isinstance(problem, Exception):
                raise problem
            return problem
        doi = unquote(parts.path).partition("10.")[2]
        if doi:
            return self._one(host, f"10.{doi}")
        query = parse_qs(parts.query)
        if host == CROSSREF and set(query["select"][0].split(",")) - CAN_BE_CHOSEN:
            return Reply(400, b"select-not-available")
        names = ("search", "search.title", "query.bibliographic", "query")
        about = next(query[n][0] for n in names if n in query)
        works = [w for w in self.works[host] if self._about(host, w, about)]
        if host == OPENALEX:
            return _json({"meta": {"count": len(works)}, "results": works})
        if host == CROSSREF:
            return _json({"status": "ok", "message": {"items": works}})
        if parts.path.endswith("/match"):
            return _json({"data": works[:1]}) if works else Reply(404, b"{}")
        return _json({"total": len(works), "data": works})

    def _one(self, host: str, doi: str) -> Reply:
        for work in self.works[host]:
            ids = work.get("externalIds", {})
            theirs = str(work.get("doi") or work.get("DOI") or ids.get("DOI"))
            if theirs.lower().removeprefix("https://doi.org/") == doi:
                return _json({"message": work} if host == CROSSREF else work)
        return Reply(404, b"Resource not found.")

    @staticmethod
    def _about(host: str, work: Json, about: str) -> bool:
        """Crossref is content with some of the words. The others want them all."""
        title = " ".join(work["title"]) if host == CROSSREF else work["title"]
        if not title:
            return True
        has = [w in title.lower() for w in about.lower().split()]
        return sum(has) >= 2 if host == CROSSREF else all(has)


def _json(value: Json) -> Reply:
    return Reply(200, json.dumps(value).encode())
