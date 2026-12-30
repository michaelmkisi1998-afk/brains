"""Reads a written reference in APA, Harvard or Vancouver form. No AI is asked, and what cannot be
read is left out, never guessed."""

import re

from modules.references.schemas import DOI, Author, Claim, doi_in

_NAME = r"[^\W\d_][^,;&()\d]*?"
_INITIALS = r"(?:[^\W\d_a-z]\.?[\s-]*){1,5}"
_APA_PERSON = re.compile(
    rf"\s*({_NAME}),\s*({_INITIALS})(?:,\s*((?:Jr|Sr)\.?|I{{2,3}}|IV))?(?=,|&|$|\s)"
)
_SHORT_PERSON = re.compile(r"^([^\d,;()]+?) ([^\W\d_a-z]{1,4})(?: (Jr|Sr|2nd|3rd|II|III))?$")
_YEAR = r"((?:1[5-9]|20)\d\d)[a-z]?"
_BY_YEAR = re.compile(rf"\(\s*(?:{_YEAR}|n\.d\.(?:-[a-z])?)(?:,[^()]*)?\s*\)[.,:]?\s*")
_BARE_YEAR = re.compile(rf"[.,]\s*{_YEAR}[.,]\s+(?=\S)")
_LATE_YEAR = re.compile(rf"(?<![\d/.-]){_YEAR}(?![\d/-])")
_OTHERS = re.compile(r",?\s*(?:&\s*|and\s+)?(?:et\.? al\.?|and others)", re.I)
_DOTS = re.compile(r"(?:\.\s?){3}|\u2026")
_EDITORS = re.compile(r"[,(\s]*\b(?:eds?|editors?)\b\.?\)?", re.I)
_PAGES = r"([A-Za-z]?\d+(?:\s?[-\u2013\u2014]\s?[A-Za-z]?\d+)?)"
_SHORT_PLACE = re.compile(rf"{_YEAR}[^;.]{{0,12}};\s*(\d+)?\s*(?:\(([^)]+)\))?\s*(?::\s*{_PAGES})?")
_LONG_PLACE = re.compile(rf",\s*(\d+)\s*(?:\(([^)]+)\))?\s*(?:[,:]\s*(?:pp?\.\s*)?{_PAGES})?")
_LOOSE_PLACE = re.compile(rf"\s(\d+)\s*(?:\(([^)]+)\))?\s*[,:]\s*(?:pp?\.\s*)?{_PAGES}(?!\d*\s*\()")
_LABEL = re.compile(
    r"\s*(?:\[[^\]]*\]|\((?:\d+(?:st|nd|rd|th) ed|Vol|Report|Publication|No\.|pp?\.)[^)]*\))$"
)
_TITLE_END = re.compile(
    r"(?<=[^\W\d_]{2})[.](?=\s|$)|[?!](?=\s|$)|(?<=\d)\.(?=\s|$)|(?<=\))\.(?=\s|$)"
)


def read(text: str) -> Claim | None:
    """Nothing if no title can be found."""
    doi = doi_in(text)
    text = DOI.sub(" ", re.sub(r"https?://(?:dx\.)?doi\.org/", " ", text)) if doi else text
    text = re.sub(
        r"https?://\S+|\bdoi:?(?=\s|$)|\b(?:Available from|PubMed PMID):.*", " ", text, flags=re.I
    )
    text = re.sub(
        r"^\s*(?:\[\d+\]|\(\d+\)|\d{1,3}[.)])\s+", "", " ".join(text.split()) + " "
    ).strip()
    if match := _BY_YEAR.search(text):
        who, more, year = text[: match.start()], text[match.end() :], match[1]
        long = True
    elif (short := _by_short_names(text)) is not None:
        who, more = short
        found = _SHORT_PLACE.search(more) or None
        late = _LATE_YEAR.findall(more)
        year, long = (found[1] if found else late[-1] if late else None), False
    elif match := _BARE_YEAR.search(text):
        who, more, year = text[: match.start()], text[match.end() :], match[1]
        long = True
    else:
        return None
    more = more.strip()
    quoted = re.match(r"['\"\u2018\u201c](.+?)[.,]?['\"\u2019\u201d][.,]?(?=\s|$)", more)
    if quoted:
        title, rest = quoted[1], more[quoted.end() :]
        more = f"{title}. {rest.strip()}"
    else:
        end = _TITLE_END.search(more)
        title, rest = (more[: end.end()], more[end.end() :]) if end else (more, "")
    if not re.search(r"[^\W\d_]{2}", title):
        return None
    if long:
        place = _LOOSE_PLACE.search(rest) or _LONG_PLACE.search(rest)
    else:
        place = _SHORT_PLACE.search(rest)
    journal = volume = issue = pages = ""
    if place:
        found = place.groups()[-3:]
        volume, issue, pages = (str(f or "") for f in found)
        if volume or issue:
            journal = rest[: place.start()].strip(" .,*_")
            journal = re.sub(r"\s*\[Internet\]$", "", journal, flags=re.I).strip(" .,")
    authors, others = _people(who, long)
    return Claim(
        title=_LABEL.sub("", title.strip(" .*_")),
        more=more,
        after="" if journal else rest.strip(" ."),
        authors=authors,
        and_others=others,
        year=int(year) if year else None,
        doi=doi,
        journal=journal,
        volume=volume,
        issue=issue,
        pages=pages,
    )


def _by_short_names(text: str) -> tuple[str, str] | None:
    """Vancouver: the authors, a full stop, and the title."""
    who, stop, more = text.partition(". ")
    if not stop:
        return None
    first = _EDITORS.sub("", who).split(",")[0].split(";")[0].strip()
    named = _SHORT_PERSON.match(first) or re.search(r"\bet al$", who)
    return (who, more) if named or _SHORT_PLACE.search(more) else None


def _people(who: str, long: bool) -> tuple[list[Author], bool]:
    others = bool(_OTHERS.search(who) or _DOTS.search(who))
    who = _EDITORS.sub(" ", _DOTS.sub(" ", _OTHERS.sub("", who))).strip(" ,;")
    if not who:
        return [], others
    if not long:
        out: list[Author] = []
        for name in filter(None, (n.strip(" .") for n in re.split("[,;]", who))):
            match = _SHORT_PERSON.match(name)
            out.append(
                Author(family=match[1], given=match[2], suffix=match[3] or "")
                if match
                else Author(family=name, organisation=True)
            )
        return out, others
    who = re.sub(r"\s+and\s+(?=[^,]+,\s*[^\W\d_a-z]\b)", " & ", who)
    out, at = [], 0
    while at < len(who):
        match = _APA_PERSON.match(who, at)
        if not match:
            break
        out.append(
            Author(family=match[1].strip(), given=match[2].strip(" ."), suffix=match[3] or "")
        )
        at = match.end()
        while at < len(who) and who[at] in " ,&;":
            at += 1
    if left := who[at:].strip(" .,;&"):  # What is no person with initials is taken as a whole name.
        out.append(Author(family=left, organisation=True))
    return out, others
