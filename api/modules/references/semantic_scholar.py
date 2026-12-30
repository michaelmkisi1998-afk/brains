"""Semantic Scholar. Its licence asks for its name wherever its data is shown, and some of the data
is not for commercial use, so no abstracts are taken."""

from typing import Any
from urllib.parse import quote, urlencode

from pydantic import Field

from modules.references import web
from modules.references.names import clean, split
from modules.references.schemas import Kind, SupplierName, Work, doi_in
from modules.references.suppliers import Shape, each, link, made, read, sensible_year


class _Ids(Shape):
    DOI: str | None = None


class _Writer(Shape):
    name: str | None = None


class _Journal(Shape):
    name: str | None = None
    volume: str | None = None
    pages: str | None = None


class _Pdf(Shape):
    url: str | None = None


class _ScholarWork(Shape):
    paperId: str
    title: str | None = None
    authors: list[_Writer] | None = None
    year: int | None = None
    venue: str | None = None
    externalIds: _Ids | None = None
    publicationTypes: list[str] | None = None
    openAccessPdf: _Pdf | None = None
    journal: _Journal | None = None


class _ScholarList(Shape):
    data: list[dict[str, Any]] = Field(default_factory=list[dict[str, Any]])


SCHOLAR_KINDS: dict[str, Kind] = {
    **{"Book": "book", "BookSection": "chapter", "Conference": "conference", "Dataset": "dataset"},
    **{"JournalArticle": "article", "Review": "article"},
}


class SemanticScholar:
    name: SupplierName = "semantic_scholar"
    fields = ",".join(_ScholarWork.model_fields)

    def __init__(self, ask: web.Ask = web.ask_once) -> None:
        self.ask = ask

    def _get(self, path: str, **query: str | int) -> bytes | None:
        key = web.settings().semantic_scholar_key.get_secret_value()
        return web.get(
            f"https://api.semanticscholar.org/graph/v1/paper/{path}"
            f"?{urlencode({**query, 'fields': self.fields})}",
            {"x-api-key": key} if key else {},
            self.ask,
        )

    def _list(self, body: bytes) -> list[Work]:
        works = each(_ScholarWork, read(_ScholarList, body).data)
        return [one for work in works if (one := self._work(work))]

    def search(self, about: str, most: int) -> list[Work]:
        body = self._get("search", query=about, limit=most)
        if body is None:
            raise web.NoAnswer("unreadable")
        return self._list(body)

    def by_title(self, title: str, author: str, year: int | None) -> list[Work]:
        body = self._get("search/match", query=title)
        return self._list(body) if body is not None else []  # It says 404 for no match.

    def look_up(self, doi: str) -> Work | None:
        body = self._get(f"DOI:{quote(doi, safe='/')}")
        return self._work(read(_ScholarWork, body)) if body is not None else None

    def _work(self, got: _ScholarWork) -> Work | None:
        journal = got.journal or _Journal()
        kinds = [SCHOLAR_KINDS[t] for t in got.publicationTypes or [] if t in SCHOLAR_KINDS]
        return made(
            self.name,
            got.paperId,
            type=kinds[0] if kinds else "other",
            title=got.title,
            authors=[split(name) for a in got.authors or [] if (name := clean(a.name))],
            year=sensible_year(got.year),
            venue=clean(journal.name or got.venue),
            volume=(journal.volume or "").strip(),
            pages=(journal.pages or "").strip(),
            doi=doi_in((got.externalIds or _Ids()).DOI or ""),
            open_copy=link(got.openAccessPdf.url if got.openAccessPdf else None),
        )
