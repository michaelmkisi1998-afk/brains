"""One small interface to each supplier. They get search words or a DOI, and nothing else."""

import re
from datetime import date
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from modules.references import web
from modules.references.names import clean, marked
from modules.references.schemas import SupplierName, Work

MOST_LETTERS = 200
MOST_WORKS = 25


class Supplier(Protocol):
    @property
    def name(self) -> SupplierName: ...

    def search(self, about: str, most: int) -> list[Work]:
        """The best matches for a few words. This and the next two may raise web.NoAnswer."""
        ...

    def by_title(self, title: str, author: str, year: int | None) -> list[Work]:
        """`author` is the first author's family name. Only some suppliers use it, or the year."""
        ...

    def look_up(self, doi: str) -> Work | None: ...


def search_words(text: str) -> str:
    """Only plain words. Addresses are dropped, and so is anything a supplier takes as a command."""
    text = re.sub(r"\S+@\S+|https?://\S+", " ", text)
    text = re.sub(r"[^\w\s'\u2019-]|_", " ", text)
    kept = ""
    for word in text.split():
        word = word.strip("-'\u2019")
        word = word.lower() if word in ("AND", "OR", "NOT") else word
        if len(kept) + len(word) >= MOST_LETTERS:
            break
        kept = f"{kept} {word}".strip()
    return kept


class Shape(BaseModel):
    """Suppliers add fields and leave others empty, so only what BRAINS uses is read."""


def read[T: BaseModel](shape: type[T], body: bytes) -> T:
    try:
        return shape.model_validate_json(body)
    except ValidationError as e:
        raise web.NoAnswer("unreadable") from e


def each[T: BaseModel](shape: type[T], items: list[dict[str, Any]]) -> list[T]:
    """One odd record must not hide the good ones."""
    out: list[T] = []
    for item in items:
        try:
            out.append(shape.model_validate(item))
        except ValidationError:
            continue
    return out


def sensible_year(year: int | None) -> int | None:
    return year if year and 1000 <= year <= date.today().year + 2 else None


def place_of(pages: str | None, article: str | None = None) -> dict[str, str | None]:
    """Many suppliers write the number of an article where its pages would be."""
    if not article and re.match(r"([a-z]+\d+|\d{5,})$", pages or "", re.I):
        return {"article_number": pages}
    return {"pages": pages, "article_number": article}


def link(url: str | None) -> str | None:
    return url if url and re.match(r"https?://[^\s\"<>]+$", url, re.I) else None


def made(supplier: SupplierName, record: str, title: str | None, **facts: Any) -> Work | None:
    """A work without a title is of no use to anybody."""
    known = {k: v for k, v in facts.items() if v not in (None, "", [])}
    if not clean(title):
        return None
    if marked(title):
        known["retracted"] = True
    known["title"] = clean(title)
    said_by: dict[str, SupplierName] = dict.fromkeys(known, supplier)
    return Work(**known, records={supplier: record}, sources=said_by)
