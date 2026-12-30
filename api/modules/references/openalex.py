"""OpenAlex. Its data is free of rights (CC0), with its abstracts. Without a key it gives about 100
searches a day to one network, and none when it is busy. Asking by DOI is free."""

from typing import Any
from urllib.parse import quote, urlencode

from modules.references import web
from modules.references.names import clean, split
from modules.references.schemas import Kind, SupplierName, Work, doi_in
from modules.references.suppliers import Shape, each, link, made, place_of, read, sensible_year


class _Named(Shape):
    display_name: str | None = None
    type: str | None = None
    host_organization_name: str | None = None


class _Authorship(Shape):
    author: _Named | None = None
    raw_author_name: str | None = None
    countries: list[str] | None = None


class _Location(Shape):
    source: _Named | None = None
    landing_page_url: str | None = None
    pdf_url: str | None = None


class _Biblio(Shape):
    volume: str | None = None
    issue: str | None = None
    first_page: str | None = None
    last_page: str | None = None


class _OpenAlexWork(Shape):
    id: str
    doi: str | None = None
    title: str | None = None
    publication_year: int | None = None
    type: str | None = None
    authorships: list[_Authorship] | None = None
    primary_location: _Location | None = None
    best_oa_location: _Location | None = None
    biblio: _Biblio | None = None
    is_retracted: bool | None = None
    is_pulled: bool | None = None
    abstract_inverted_index: dict[str, list[int]] | None = None


class _OpenAlexList(Shape):
    results: list[dict[str, Any]]


OPENALEX_KINDS: dict[str, Kind] = {
    **dict.fromkeys(("article", "review", "letter", "editorial", "data-paper"), "article"),
    **dict.fromkeys(("software-paper", "book-review", "erratum", "retraction"), "article"),
    **{"book": "book", "book-chapter": "chapter", "reference-entry": "chapter"},
    **{"dissertation": "thesis", "report": "report", "standard": "report", "dataset": "dataset"},
    **{"conference-paper": "conference", "conference-abstract": "conference"},
}


class OpenAlex:
    name: SupplierName = "openalex"
    fields = ",".join(_OpenAlexWork.model_fields)

    def __init__(self, ask: web.Ask = web.ask_once) -> None:
        self.ask = ask

    def _get(self, path: str, **query: str | int) -> bytes | None:
        key = web.settings().openalex_key.get_secret_value()
        query["select"] = self.fields
        return web.get(
            f"https://api.openalex.org/{path}?{urlencode(query)}",
            {"Authorization": f"Bearer {key}"} if key else {},
            self.ask,
        )

    def _list(self, **query: str | int) -> list[Work]:
        # OpenAlex hides retracted works unless it is asked for them, and BRAINS must warn of them.
        body = self._get("works", **query, include_pulled="true")
        if body is None:
            raise web.NoAnswer("unreadable")
        works = each(_OpenAlexWork, read(_OpenAlexList, body).results)
        return [one for work in works if (one := self._work(work))]

    def search(self, about: str, most: int) -> list[Work]:
        return self._list(search=about, per_page=most)

    def by_title(self, title: str, author: str, year: int | None) -> list[Work]:
        return self._list(**{"search.title": title}, per_page=10)

    def look_up(self, doi: str) -> Work | None:
        body = self._get(f"works/doi:{quote(doi, safe='/')}")
        return self._work(read(_OpenAlexWork, body)) if body is not None else None

    def _work(self, got: _OpenAlexWork) -> Work | None:
        place = got.primary_location or _Location()
        source = place.source or _Named()
        biblio = got.biblio or _Biblio()
        first, last = biblio.first_page or "", biblio.last_page or ""
        authors = [
            split(name, bool(a.author and a.author.type == "organization"))
            for a in got.authorships or []
            if (name := clean((a.author and a.author.display_name) or a.raw_author_name))
        ]
        at = sorted(
            (place, word)
            for word, all in (got.abstract_inverted_index or {}).items()
            for place in all
        )
        best = got.best_oa_location or _Location()
        return made(
            self.name,
            got.id.rsplit("/", 1)[-1],
            type=OPENALEX_KINDS.get(got.type or "", "other"),
            title=got.title,
            authors=authors,
            year=sensible_year(got.publication_year),
            # A repository only keeps a copy. It is not where the work came out.
            venue=clean(source.display_name) if source.type != "repository" else "",
            volume=biblio.volume,
            issue=biblio.issue,
            **place_of(f"{first}-{last}" if last and last != first else first),
            doi=doi_in(got.doi or ""),
            url=link(place.landing_page_url),
            abstract=" ".join(word for _, word in at)[:20_000],
            open_copy=link(best.pdf_url) or link(best.landing_page_url),
            retracted=(
                None
                if got.is_retracted is None and got.is_pulled is None
                else bool(got.is_retracted or got.is_pulled)
            ),
            countries=sorted({c for a in got.authorships or [] for c in a.countries or []}),
        )
