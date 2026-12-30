"""APA, 7th edition. Titles are printed as they were given: which words are names, and so keep their
capital, only a person can tell."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from modules.references.lines import MONTHS, Line, address, initials, ordinal
from modules.references.schemas import Author, Details

MOST_NAMED = 20
QUOTED = {"article", "chapter"}
"""Parts of something larger. Their titles are never in italics."""


def _dash(pages: str) -> str:
    return re.sub(r"\s*[-\u2013\u2014]+\s*", "\u2013", pages)


def _and(names: Sequence[str], word: str = "&", comma_for_two: bool = False) -> str:
    if len(names) < 2:
        return "".join(names)
    comma = "," if len(names) > 2 or comma_for_two else ""
    return f"{', '.join(names[:-1])}{comma} {word} {names[-1]}"


def _short_given(author: Author) -> str:
    return re.sub(r" (?=-)", "", " ".join(f"{i}." for i in initials(author.given)))


def _inverted(author: Author) -> str:
    if author.organisation:
        return author.family
    return ", ".join(filter(None, (author.family, _short_given(author), author.suffix)))


def _straight(author: Author) -> str:
    return " ".join(filter(None, (_short_given(author), author.family)))


def _names(authors: Sequence[Author]) -> str:
    names = [_inverted(a) for a in authors]
    if len(names) > MOST_NAMED:
        return f"{', '.join(names[:19])}, . . . {names[-1]}"
    return _and(names, comma_for_two=True)


def _makers(details: Details) -> list[Author]:
    """Whoever stands first. The editors, if a whole book has no author."""
    return details.authors or ([] if details.type in ("chapter", "conference") else details.editors)


def _is_talk(details: Details) -> bool:
    return details.type == "conference" and not details.venue


# The order of the list, and the letters behind the years


def _letters(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).lower()
    return "".join(c for c in text if c.isalnum())


def _person(author: Author) -> tuple[str, str]:
    return _letters(author.family), "".join(initials(author.given)).replace("-", "").lower()


def _title_key(title: str) -> str:
    return _letters(re.sub(r"^\W*(the|an|a)\s+", "", title, flags=re.I))


Who = tuple[tuple[str, str], ...]


def _who(details: Details) -> Who:
    makers = _makers(details)
    return tuple(map(_person, makers)) if makers else ((_title_key(details.title), ""),)


def _full_date(details: Details) -> tuple[int, int]:
    if details.type != "web" and not _is_talk(details):
        return 0, 0
    return details.month or 0, details.day or 0


def _place(details: Details) -> tuple[object, ...]:
    return (_who(details), details.year or 0, _full_date(details), _title_key(details.title))


def _alike(a: Who, b: Who) -> int:
    """How many names are the same before the first that is not."""
    return next(
        (n for n, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b))
    )


@dataclass(frozen=True)
class Label:
    """How one source is named in the text and dated in the list."""

    names: tuple[str, ...]
    """The family names to show, with "et al." as the last one where it belongs."""
    year: str
    title: bool = False
    italic: bool = False


class Apa:
    """Knows all the cited sources, because what one is called depends on the others. Make one for
    a whole document, not one for each citation."""

    def __init__(self, library: Mapping[str, Details]) -> None:
        self.library = library
        self.order = sorted(library, key=lambda k: (_place(library[k]), k))
        self._at = {k: n for n, k in enumerate(self.order)}
        self._same: defaultdict[tuple[Who, int | None], dict[str, int]] = defaultdict(dict)
        """Sources of the same people and year, and the place of each among them."""
        self._given: defaultdict[str, set[str]] = defaultdict(set)
        """The initials that go with each family name of a first author."""
        for key in self.order:
            details = library[key]
            same = self._same[_who(details), details.year]
            same[key] = len(same)
            if makers := _makers(details):
                family, given = _person(makers[0])
                self._given[family].add(given)
        self._enough = self._names_needed()
        self.labels = {k: self._label(k) for k in self.order}

    def _year(self, key: str) -> str:
        mine = self.library[key]
        same = self._same[_who(mine), mine.year]
        letter = ""
        if len(same) > 1:
            at = same[key]
            letter = (chr(96 + at // 26) if at >= 26 else "") + chr(97 + at % 26)
        if mine.year is None:
            return f"n.d.-{letter}" if letter else "n.d."
        return f"{mine.year}{letter}"

    def _label(self, key: str) -> Label:
        mine = self.library[key]
        makers = _makers(mine)
        if not makers:
            words = mine.title.split(":")[0].split()
            short = " ".join(words[:4] if len(words) > 6 else words)
            return Label((short,), self._year(key), True, mine.type not in QUOTED)
        first = makers[0].family
        if self._shared(makers[0]):
            first = _straight(makers[0])
        names = [first, *(a.family for a in makers[1:])]
        if len(names) > 2:
            show = self._enough[_who(mine), mine.year]
            if show < len(names) - 1:  # "et al." may not stand for one person only.
                names = [*names[:show], "et al."]
        return Label(tuple(names), self._year(key))

    def _shared(self, author: Author) -> bool:
        """Another first author has the same family name, so initials keep the two apart."""
        family, given = _person(author)
        return bool(self._given[family] - {given})

    def _names_needed(self) -> dict[tuple[Who, int | None], int]:
        """How many names tell the sources of three people or more from others of the same year."""
        years: defaultdict[int | None, list[Who]] = defaultdict(list)
        for who, year in self._same:
            if len(who) > 2:
                years[year].append(who)
        out: dict[tuple[Who, int | None], int] = {}
        for year, all_of_them in years.items():
            # In this order, whoever is most alike stands next to it.
            row = sorted(all_of_them)
            alike = [0, *(_alike(a, b) for a, b in pairwise(row)), 0]
            for n, who in enumerate(row):
                out[who, year] = max(alike[n], alike[n + 1]) + 1
        return out

    # In the text

    def in_text(self, cited: Sequence[tuple[str, str]], narrative: bool) -> Line:
        """`cited` holds keys, each with a place in the source or nothing."""
        line = Line()
        if narrative:
            for i, (key, where) in enumerate(cited):
                if i:
                    line.add(" and " if i == len(cited) - 1 else ", ")
                label = self.labels[key]
                self._name(line, label, "and", "")
                line.add(f" ({', '.join(filter(None, (label.year, where)))})")
            return line
        line.add("(")
        before: Label | None = None
        in_order = sorted(cited, key=lambda c: self._at[c[0]])
        for n, (key, where) in enumerate(in_order):
            label = self.labels[key]
            if before and (before.names, before.title) == (label.names, label.title):
                line.add(", ")
            else:
                line.add("; " if n else "")
                self._name(line, label, "&", ",")
                line.add(" " if label.title and not label.italic else ", ")
            line.add(", ".join(filter(None, (label.year, where))))
            before = None if where else label  # A page is of one source, so the next starts anew.
        return line.add(")")

    @staticmethod
    def _name(line: Line, label: Label, word: str, comma: str) -> None:
        if label.title:
            text = label.names[0]
            line.add(text if label.italic else f"\u201c{text}{comma}\u201d", label.italic)
        elif label.names[-1] == "et al.":
            line.add(", ".join(label.names) if len(label.names) > 2 else " ".join(label.names))
        else:
            line.add(_and(label.names, word))

    # In the list

    def entry(self, key: str) -> Line:
        details = self.library[key]
        makers, line = _makers(details), Line()
        date = f"({self._date(key)})."
        if makers:
            line.add(_names(makers))
            if makers is details.editors:
                line.add(f" ({'Ed.' if len(makers) == 1 else 'Eds.'})")
            line.stop().add(f" {date}").space()
        self._title(line, details)
        if not makers:
            line.stop().add(f" {date}")
        line.stop()
        self._where(line, details, _inverted(makers[0]) if len(makers) == 1 else "")
        if link := address(details):
            line.space()
            if details.accessed and not details.year and not details.doi:
                read = details.accessed
                line.add(f"Retrieved {MONTHS[read.month - 1]} {read.day}, {read.year}, from ")
            line.add(link)
        return line

    def _date(self, key: str) -> str:
        details, year = self.library[key], self.labels[key].year
        month, day = _full_date(details)
        if not month or not details.year:
            return year
        days = f" {day}" if day else ""
        if days and details.last_day and details.last_day != day:
            days += f"\u2013{details.last_day}"
        return f"{year}, {MONTHS[month - 1]}{days}"

    @staticmethod
    def _title(line: Line, details: Details) -> None:
        part = details.type in QUOTED or (details.type == "conference" and bool(details.venue))
        line.add(details.title, not part)
        if part:
            return
        inside = [details.number]
        if details.type == "book":
            volume = f"Vol. {details.volume}" if details.volume else ""
            inside = [_edition(details), volume]
        if text := ", ".join(filter(None, inside)):
            line.add(f" ({text})")
        label = details.label
        if details.type == "thesis":
            label = label or "Thesis"
            if _is_published(details):
                label = ", ".join(filter(None, (label, details.publisher)))
            elif not label.lower().startswith("unpublished"):
                label = f"Unpublished {label[0].lower()}{label[1:]}"
        elif _is_talk(details):
            label = label or "Conference presentation"
        elif details.type == "dataset":
            label = label or "Data set"
        if label:
            line.add(f" [{label}]")

    @staticmethod
    def _where(line: Line, details: Details, only_author: str) -> None:
        publisher = details.publisher if details.publisher != only_author else ""
        if details.type == "article":
            _journal(line, details)
        elif details.type == "chapter" or (details.type == "conference" and details.venue):
            line.add(" In ")
            if editors := details.editors:
                role = "Ed." if len(editors) == 1 else "Eds."
                line.add(f"{_and([_straight(e) for e in editors])} ({role}), ")
            line.add(details.venue, True)
            volume = f"Vol. {details.volume}" if details.volume else ""
            many = "pp." if re.search(r"[-\u2013,]", details.pages) else "p."
            pages = f"{many} {_dash(details.pages)}" if details.pages else ""
            if text := ", ".join(filter(None, (_edition(details), volume, pages))):
                line.add(f" ({text})")
            line.stop().part(publisher)
        elif details.type == "thesis":
            line.part(details.venue if _is_published(details) else details.publisher)
        elif details.type == "conference":
            line.part(", ".join(filter(None, (details.event, details.event_place))))
        elif details.type == "web":
            line.part(details.venue if details.venue != only_author else "")
        else:
            line.part(publisher or (details.venue if details.venue != only_author else ""))


def _edition(details: Details) -> str:
    return f"{ordinal(details.edition)} ed." if details.edition and details.edition > 1 else ""


def _is_published(details: Details) -> bool:
    return bool(details.venue or details.doi or details.url)


def _journal(line: Line, details: Details) -> None:
    if not details.venue:
        return
    line.space().add(details.venue, True)
    if details.volume:
        line.add(", ").add(details.volume, True)
    if details.issue:
        line.add(f"{'' if details.volume else ', '}({details.issue})")
    if details.article_number:
        line.add(f", Article {details.article_number}")
    elif details.pages:
        line.add(f", {_dash(details.pages)}")
    line.stop()
