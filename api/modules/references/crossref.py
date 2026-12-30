"""Crossref, where publishers register their DOIs. Its facts are free to use, but its abstracts
belong to the publishers, so they are not taken. It wants one question at a time."""

import re
from typing import Any
from urllib.parse import quote, urlencode

from pydantic import Field

from modules.references import web
from modules.references.names import clean
from modules.references.schemas import Author, Kind, SupplierName, Work, doi_in
from modules.references.suppliers import Shape, each, made, place_of, read, sensible_year


class _Person(Shape):
    given: str | None = None
    family: str | None = None
    name: str | None = None
    suffix: str | None = None


class _Date(Shape):
    parts: list[list[int | None]] = Field(default_factory=list[list[int | None]])

    @property
    def values(self) -> list[int | None]:
        return [*(self.parts[0] if self.parts else []), None, None, None][:3]


class _Update(Shape):
    type: str | None = None


class _Event(Shape):
    name: str | None = None
    location: str | None = None


class _CrossrefWork(Shape):
    DOI: str
    type: str | None = None
    title: list[str] | None = None
    subtitle: list[str] | None = None
    author: list[_Person] | None = None
    editor: list[_Person] | None = None
    container: list[str] | None = None
    issued: _Date | None = None
    printed: _Date | None = None
    volume: str | None = None
    issue: str | None = None
    page: str | None = None
    article: str | None = None
    publisher: str | None = None
    place: str | None = None
    edition: str | None = None
    updates: list[_Update] | None = None
    event: _Event | None = None
    degree: list[str] | None = None


THEIR_NAMES = {
    **{"container": "container-title", "printed": "published-print", "article": "article-number"},
    **{"place": "publisher-location", "edition": "edition-number", "updates": "updated-by"},
}
CROSSREF_KINDS: dict[str, Kind] = {
    **dict.fromkeys(("journal-article",), "article"),
    **dict.fromkeys(("book", "monograph", "edited-book", "reference-book"), "book"),
    **dict.fromkeys(("book-chapter", "book-section", "book-part", "reference-entry"), "chapter"),
    **dict.fromkeys(("report", "report-series", "report-component", "standard"), "report"),
    **{"dissertation": "thesis", "proceedings-article": "conference", "dataset": "dataset"},
}


def _ours(item: dict[str, Any]) -> dict[str, Any]:
    out = {ours: item[theirs] for ours, theirs in THEIR_NAMES.items() if theirs in item}
    out |= {k: v for k, v in item.items() if k in _CrossrefWork.model_fields}
    for name in ("issued", "printed"):
        if isinstance(out.get(name), dict):
            out[name] = {"parts": out[name].get("date-parts") or []}
    return out


class _CrossrefOne(Shape):
    message: dict[str, Any]


class _CrossrefItems(Shape):
    items: list[dict[str, Any]]


class _CrossrefList(Shape):
    message: _CrossrefItems


def _people(people: list[_Person] | None) -> list[Author]:
    out: list[Author] = []
    for p in people or []:
        if family := clean(p.family):
            suffix = clean(p.suffix)
            out.append(Author(family=family, given=clean(p.given), suffix=suffix))
        elif name := clean(p.name):
            out.append(Author(family=name, organisation=True))
    return out


class Crossref:
    name: SupplierName = "crossref"
    # A search refuses to give the edition. Only a look-up by DOI has it.
    fields = ",".join(THEIR_NAMES.get(f, f) for f in _CrossrefWork.model_fields if f != "edition")

    def __init__(self, ask: web.Ask = web.ask_once) -> None:
        self.ask = ask

    def _get(self, path: str) -> bytes | None:
        contact = web.settings().crossref_contact.get_secret_value()
        who = {"User-Agent": f"reference-check/1.0 (mailto:{contact})"} if contact else {}
        return web.get(f"https://api.crossref.org/v1/{path}", who, self.ask)

    def search(self, about: str, most: int) -> list[Work]:
        query = {"query.bibliographic": about, "rows": most, "select": self.fields}
        body = self._get(f"works?{urlencode(query)}")
        if body is None:
            raise web.NoAnswer("unreadable")
        works = each(_CrossrefWork, [_ours(i) for i in read(_CrossrefList, body).message.items])
        return [one for work in works if (one := self._work(work))]

    def by_title(self, title: str, author: str, year: int | None) -> list[Work]:
        return self.search(" ".join(filter(None, (title, author, str(year or "")))), 10)

    def look_up(self, doi: str) -> Work | None:
        body = self._get(f"works/{quote(doi, safe='')}")
        if body is None:
            return None
        works = each(_CrossrefWork, [_ours(read(_CrossrefOne, body).message)])
        if not works:
            raise web.NoAnswer("unreadable")
        return self._work(works[0])

    def _work(self, got: _CrossrefWork) -> Work | None:
        title, subtitle = (some[0] if some else "" for some in (got.title, got.subtitle))
        if title and subtitle and clean(subtitle).lower() not in clean(title).lower():
            title = f"{title}: {subtitle}"
        # The year of the issue is what a reference list gives, not that of the first web page.
        year = (got.printed or _Date()).values[0] or (got.issued or _Date()).values[0]
        number = re.match(r"\d+", got.edition or "")
        event = got.event or _Event()
        return made(
            self.name,
            got.DOI.lower(),
            type=CROSSREF_KINDS.get(got.type or "", "other"),
            title=title,
            authors=_people(got.author),
            editors=_people(got.editor),
            year=sensible_year(year),
            venue=clean(got.container[0]) if got.container else "",
            volume=got.volume,
            issue=got.issue,
            **place_of(got.page, got.article),
            edition=int(number[0]) if number and len(number[0]) < 4 else None,
            publisher=clean(got.publisher),
            place=clean(got.place),
            label=clean(got.degree[0]) if got.degree else "",
            event=clean(event.name),
            event_place=clean(event.location),
            doi=doi_in(got.DOI),
            retracted=any(
                (u.type or "").lower() in ("retraction", "withdrawal", "removal")
                for u in got.updates or []
            ),
        )
