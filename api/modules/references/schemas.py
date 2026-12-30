"""What is known of a source, whoever says so, and what a check of it can answer."""

import re
from datetime import date
from typing import Literal
from urllib.parse import unquote

from pydantic import BaseModel, Field

SupplierName = Literal["openalex", "crossref", "semantic_scholar"]
Kind = Literal[
    "article", "book", "chapter", "thesis", "report", "web", "conference", "dataset", "other"
]


class Author(BaseModel):
    family: str
    """An organisation's whole name, if it is one."""
    given: str = ""
    """First names or initials, as the source has them."""
    suffix: str = ""
    """Such as Jr. or III."""
    organisation: bool = False
    unsure: bool = False
    """The supplier gave one line, and BRAINS guessed where the family name starts."""

    @property
    def whole(self) -> str:
        return f"{self.given} {self.family}".strip()


class Details(BaseModel):
    """Everything that a reference list may need. What is not known stays empty."""

    type: Kind = "article"
    title: str
    authors: list[Author] = []
    editors: list[Author] = []
    year: int | None = None
    month: int | None = Field(default=None, ge=1, le=12)
    day: int | None = Field(default=None, ge=1, le=31)
    last_day: int | None = Field(default=None, ge=1, le=31)
    """Of a conference that lasts longer than a day."""
    venue: str = ""
    """The journal, the book that a chapter is in, the proceedings, or the name of the website."""
    venue_short: str = ""
    """The journal's short name in MEDLINE, which Vancouver asks for."""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    article_number: str = ""
    edition: int | None = None
    publisher: str = ""
    """For a thesis, the university."""
    place: str = ""
    number: str = ""
    """Of a report or a thesis, with its own word, such as "Report No. 12"."""
    label: str = ""
    """What a thesis or a talk calls itself, such as "Master's thesis" or "Paper presentation"."""
    event: str = ""
    """The conference."""
    event_place: str = ""
    """Where the conference was. `place` is where the publisher is."""
    doi: str = ""
    url: str = ""
    accessed: date | None = None


class Work(Details):
    """A source as the suppliers know it."""

    abstract: str | None = None
    open_copy: str | None = None
    """Where anybody may read it."""
    retracted: bool | None = None
    """Nothing means that no supplier who answered could say."""
    countries: list[str] = []
    """Two-letter codes of the countries that the authors work in. Not where the study was done."""
    records: dict[SupplierName, str] = {}
    """Each supplier that has this work, with its own number for it."""
    sources: dict[str, SupplierName] = {}
    """Who said what: the name of each fact above that is not empty, and its supplier."""


class NoReply(BaseModel):
    """A supplier that could not answer, so that nobody takes its silence for a no."""

    supplier: SupplierName
    reason: Literal["down", "slow", "busy", "refused", "unreadable"]


class Found(BaseModel):
    works: list[Work]
    missing: list[NoReply]


Fact = Literal["title", "authors", "year", "doi", "journal", "volume", "issue", "pages"]


class Difference(BaseModel):
    fact: Fact
    yours: str
    theirs: str


class Checked(BaseModel):
    answer: Literal["verified", "different", "not_found", "could_not_check"]
    explanation: str
    work: Work | None = None
    """The real work. Without it, nothing was found."""
    agree: list[Fact] = []
    """What was compared and is right. Anything else, such as a publisher, was not compared."""
    differences: list[Difference] = []
    missing: list[NoReply] = []

    @property
    def retracted(self) -> bool | None:
        return self.work.retracted if self.work else None


class Claim(BaseModel):
    """What a researcher says that a source is."""

    title: str
    more: str = ""
    """The written text from the title on, because nobody can be sure where a title ends."""
    authors: list[Author] = []
    and_others: bool = False
    """It names only some of its authors, such as with "et al."."""
    year: int | None = None
    doi: str = ""
    after: str = ""
    """What a written reference has behind its title, if no journal could be told in it."""
    journal: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""


DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"\u201c\u201d]+", re.I)
LONGEST_DOI = 300
"""Real ones have fewer than 100 letters."""
PAIRS = {")": "(", "]": "[", ">": "<"}


def doi_in(text: str) -> str:
    """The first DOI in a text, in the one form that BRAINS keeps, or nothing."""
    match = DOI.search(unquote(text) if re.search("%2f|%28|%3c", text, re.I) else text)
    if not match or len(match[0]) > LONGEST_DOI:
        return ""
    doi = match[0]
    while True:  # Old DOIs may hold brackets, so only a closing one too many is not part of it.
        end = doi[-1]
        if end in ".,;:'\u2019" or (end in PAIRS and doi.count(end) > doi.count(PAIRS[end])):
            doi = doi[:-1]
        else:
            return doi.lower()
