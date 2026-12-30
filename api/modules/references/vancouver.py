"""Vancouver, as the National Library of Medicine shows it in its samples. It has no italics."""

import re
from collections.abc import Sequence

from modules.references.lines import MONTHS, Line, initials, ordinal
from modules.references.schemas import Author, Details

MOST_NAMED = 6
SUFFIXES = {"ii": "2nd", "iii": "3rd", "iv": "4th"}


def _name(author: Author) -> str:
    if author.organisation:
        return author.family
    letters = "".join(initials(author.given)).replace("-", "")[:2]
    suffix = author.suffix.strip(".")
    suffix = SUFFIXES.get(suffix.lower(), suffix)
    return " ".join(filter(None, (author.family, letters, suffix)))


def _names(authors: Sequence[Author]) -> str:
    out = ""
    for i, author in enumerate(authors[:MOST_NAMED]):
        if i:
            out += "; " if author.organisation or authors[i - 1].organisation else ", "
        out += _name(author)
    return f"{out}, et al." if len(authors) > MOST_NAMED else out


def _editors(details: Details) -> str:
    return f"{_names(details.editors)}, editor{'s' if len(details.editors) > 1 else ''}"


def _day(year: int, month: int | None, day: int | None = None, last: int | None = None) -> str:
    text = str(year)
    if month:
        text += f" {MONTHS[month - 1][:3]}"
        if day:
            text += f" {day}" + (f"-{last}" if last and last != day else "")
    return text


def _pages(pages: str) -> str:
    """284-287 becomes 284-7."""
    pages = re.sub(r"\s*[-\u2013\u2014]+\s*", "-", pages)
    match = re.fullmatch(r"([A-Za-z]*)(\d+)-\1(\d+)", pages)
    if not match:
        return pages
    letter, first, last = match.groups()
    if len(first) == len(last):
        same = 0
        while same < len(last) - 1 and first[same] == last[same]:
            same += 1
        last = last[same:]
    return f"{letter}{first}-{last}"


def entry(details: Details) -> Line:
    line = Line()
    if details.authors:
        line.add(_names(details.authors)).stop()
    elif details.editors and details.type not in ("chapter", "conference"):
        line.add(_editors(details)).stop()
    online = bool(details.url and not details.doi)
    title = details.title
    if details.type == "thesis":
        kind = re.sub(r"^unpublished\s+", "", details.label.strip().lower())
        title += f" [{'dissertation' if 'dissertation' in kind or not kind else kind}]"
    elif details.type == "dataset":
        title += " [dataset]"
    elif details.type == "web" or (online and details.accessed and details.type != "article"):
        title += " [Internet]"
    line.space().add(title).stop()
    if details.type == "article":
        _journal(line, details)
    elif details.type == "conference" and not details.venue:
        _talk(line, details)
    else:
        if details.type in ("chapter", "conference"):
            _inside(line, details)
        elif details.edition and details.edition > 1:
            line.add(f" {ordinal(details.edition)} ed.")
        _published(line, details)
        if details.type in ("chapter", "conference") and details.pages:
            line.add(f" p. {_pages(details.pages)}.")
        if details.number:
            line.part(re.sub(r"^Report No\.?:?\s*", "Report No.: ", details.number))
    if details.doi:
        line.add(f" doi: {details.doi}.")
    elif details.url:
        line.add(f" Available from: {details.url}")
    return line


def _journal(line: Line, details: Details) -> None:
    line.part(details.venue_short or details.venue)
    line.space().add(str(details.year) if details.year else "[date unknown]")
    line.add(_read(details))
    issue = f"({details.issue})" if details.issue else ""
    if details.volume or issue:
        line.add(f";{details.volume}{issue}")
    if pages := details.article_number or _pages(details.pages):
        line.add(f":{pages}")
    line.stop()


def _talk(line: Line, details: Details) -> None:
    line.add(f" Paper presented at: {details.event}" if details.event else "")
    date = _held(details) or (str(details.year) if details.year else "[date unknown]")
    line.add("; " if details.event else " ").add(date)
    line.add(f"; {details.event_place}" if details.event_place else "").stop()


def _held(details: Details) -> str:
    if not details.year or not details.month:
        return ""
    return _day(details.year, details.month, details.day, details.last_day)


def _inside(line: Line, details: Details) -> None:
    line.add(" In: ")
    if details.editors:
        line.add(f"{_editors(details)}. ")
    held = _held(details) if details.type == "conference" else ""
    line.add("; ".join(filter(None, (details.venue, held, details.event_place)))).stop()
    if details.edition and details.edition > 1:
        line.add(f" {ordinal(details.edition)} ed.")


def _published(line: Line, details: Details) -> None:
    by = details.publisher or (
        details.venue if details.type not in ("chapter", "conference") else ""
    )
    line.space()
    if by:
        line.add(f"{details.place}: {by}; " if details.place else f"{by}; ")
    if not details.year:
        line.add("[date unknown]")
    elif details.type in ("report", "web"):
        line.add(_day(details.year, details.month, details.day))
    else:
        line.add(str(details.year))
    line.add(_read(details)).stop()


def _read(details: Details) -> str:
    """The day on which it was read, for what is only on the internet."""
    read = details.accessed
    if not read or details.doi or not details.url:
        return ""
    return f" [cited {_day(read.year, read.month, read.day)}]"


def in_text(cited: Sequence[tuple[int, str]]) -> Line:
    """Numbers with a place in the source or nothing. Three or more in a row become a range."""
    where: dict[int, str] = {}
    for number, place in cited:
        where[number] = where.get(number) or place
    rows: list[list[int]] = []
    for number in sorted(where):
        if rows and not where[number] and not where[rows[-1][-1]] and number == rows[-1][-1] + 1:
            rows[-1].append(number)
        else:
            rows.append([number])
    parts: list[str] = []
    for row in rows:
        if len(row) > 2:
            parts.append(f"{row[0]}-{row[-1]}")
        else:
            parts += [f"{n} {where[n]}".strip() for n in row]
    return Line().add(f"({','.join(parts)})")
