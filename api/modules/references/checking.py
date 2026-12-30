"""Is this reference real, and is it written as the real one is?

Only facts that a supplier confirms make a reference verified. Whatever is in doubt is a difference,
and a supplier that is silent never counts as a no."""

import re
from collections.abc import Sequence

from modules.references.matching import grouped, merged
from modules.references.names import close, same_journal, same_person, words
from modules.references.reading import read
from modules.references.schemas import (
    Author,
    Checked,
    Claim,
    Details,
    Difference,
    Fact,
    NoReply,
    Work,
    doi_in,
)
from modules.references.search import Answers, all_suppliers, ask_all, by_doi
from modules.references.suppliers import Supplier, search_words

NEEDED = {"openalex", "crossref"}
"""Without both of these, "not found" would be a guess. Semantic Scholar did not know a well-known
paper in Nature on 29 December 2026."""
NOT_KNOWN = "not recorded"
LONGEST = 3000


def check_written(text: str, suppliers: Sequence[Supplier] | None = None) -> Checked:
    """A whole reference as it stands in a list, or only a DOI."""
    if len(text) > LONGEST:
        return Checked(
            answer="could_not_check",
            explanation="This is too long for one reference. Check them one at a time.",
        )
    doi = doi_in(text)
    bare = re.sub(r"https?://(dx\.)?doi\.org/|doi:?", "", text, flags=re.I).strip(" .<>[]()")
    if doi and bare.lower() == doi:
        return check_doi(doi, suppliers)
    claim = read(text)
    if claim is None:
        return Checked(
            answer="could_not_check",
            explanation="BRAINS could not tell which part of this is the title. Fill in the title, "
            "the authors and the year one by one, then check again.",
        )
    return check_claim(claim, suppliers)


def check_details(details: Details, suppliers: Sequence[Supplier] | None = None) -> Checked:
    """A source from the library, whose facts are already apart."""
    claim = Claim(
        title=details.title,
        more=details.title,
        authors=details.authors or details.editors,
        year=details.year,
        doi=doi_in(details.doi),
        journal=details.venue if details.type == "article" else "",
        volume=details.volume,
        issue=details.issue,
        pages=details.pages or details.article_number,
    )
    return check_claim(claim, suppliers)


def check_doi(doi: str, suppliers: Sequence[Supplier] | None = None) -> Checked:
    """Says only that the DOI is real and what it belongs to. Whether that is the work the
    researcher means, only the researcher can say."""
    got = by_doi(doi_in(doi), all_suppliers() if suppliers is None else suppliers)
    group = [w for works in got.works for w in works]
    if not group:
        return _nothing(got.missing, "this DOI")
    work = merged(group)
    return Checked(
        answer="verified",
        explanation=f'This DOI is real. It belongs to "{work.title}". Check that this is the '
        f"source you mean.{_warning(work)}",
        work=work,
        missing=got.missing,
    )


def check_claim(claim: Claim, suppliers: Sequence[Supplier] | None = None) -> Checked:
    suppliers = all_suppliers() if suppliers is None else suppliers
    by_number = by_doi(claim.doi, suppliers) if claim.doi else Answers([], [])
    owner = [w for works in by_number.works for w in works]
    if owner:
        result = compare(claim, owner)
        if _meant(claim, owner) or {"authors", "year"} <= set(result[0]):
            return _compared(result, merged(owner), by_number.missing)
    first = claim.authors[0].family if claim.authors else ""
    about = search_words(claim.title)
    by_title = (
        ask_all(suppliers, lambda s: s.by_title(about, first, claim.year))
        if about
        else Answers([], [])
    )
    missing = _together(by_number.missing, by_title.missing)
    likely = [g for g in grouped(by_title.works) if _meant(claim, g)]
    if likely:
        result, group = min(((compare(claim, g), g) for g in likely), key=lambda p: len(p[0][1]))
        work = merged(group)
        if claim.doi and not work.doi:
            if not owner and _unsure(by_number.missing):
                return _nothing(missing, "its DOI")
            result[1].append(Difference(fact="doi", yours=claim.doi, theirs=NOT_KNOWN))
        extra = f' The DOI belongs to another work: "{merged(owner).title}".' if owner else ""
        return _compared(result, work, missing, extra)
    if owner:
        return _compared(
            compare(claim, owner),
            merged(owner),
            missing,
            " The DOI is real, but it belongs to another work, and BRAINS did not find the one "
            "that you describe.",
        )
    return _nothing(missing, "this reference")


def _unsure(missing: Sequence[NoReply]) -> bool:
    return bool(NEEDED & {m.supplier for m in missing})


def _together(one: Sequence[NoReply], two: Sequence[NoReply]) -> list[NoReply]:
    return list({m.supplier: m for m in [*one, *two]}.values())


def _warning(work: Work) -> str:
    if work.retracted:
        return " Take care: this work was retracted, so do not rest a claim on it."
    if work.retracted is None:
        return " Nobody who answered could say whether it was retracted."
    return ""


def _nothing(missing: list[NoReply], what: str) -> Checked:
    if _unsure(missing):
        return Checked(
            answer="could_not_check",
            explanation=f"BRAINS could not check {what} now, because not every supplier answered. "
            "Try again later.",
            missing=missing,
        )
    return Checked(
        answer="not_found",
        explanation=f"Nobody who answered knows {what}. It may be wrong or made up. Local reports, "
        "theses and small journals are often not listed, so keep a copy of the source itself.",
        missing=missing,
    )


def _compared(
    result: tuple[list[Fact], list[Difference]],
    work: Work,
    missing: list[NoReply],
    extra: str = "",
) -> Checked:
    agree, found = result
    if not found:
        return Checked(
            answer="verified",
            explanation=f"This work is real, and your reference agrees with it on: "
            f"{', '.join(agree)}.{_warning(work)}",
            work=work,
            agree=agree,
            missing=missing,
        )
    names = ", ".join(d.fact for d in found)
    return Checked(
        answer="different",
        explanation=f"Your reference does not agree with the real work. Look at: {names}."
        f"{extra}{_warning(work)}",
        work=work,
        agree=agree,
        differences=found,
        missing=missing,
    )


# Comparing


def _titles(claim: Claim) -> list[str]:
    """Each way that the title could end, because titles may hold full stops themselves."""
    ends = [m.end() if m[0] in "?!" else m.start() for m in _END.finditer(claim.more)]
    return [claim.title, *(claim.more[:end] for end in ends if end)]


_END = re.compile(r"[.?!\[]|\((?=\d+(?:st|nd|rd|th) ed|Vol|Report|Publication|No\.|pp?\.)|$")


def _same_title(yours: str, theirs: str) -> bool:
    """A question mark that the real title does not have may be the start of a made-up part."""
    mark = yours.rstrip()[-1:]
    return words(yours) == words(theirs) and (mark not in ("?", "!") or mark in theirs[-3:])


def _meant(claim: Claim, group: Sequence[Work]) -> bool:
    """The claim is about this work, even if some of it is wrong."""
    for work in group:
        if not any(close(title, work.title) for title in _titles(claim)):
            continue
        author = bool(claim.authors and work.authors) and same_person(
            claim.authors[0], work.authors[0]
        )
        year = bool(claim.year and work.year) and abs((claim.year or 0) - (work.year or 0)) <= 1
        # Many works share a short title, so that alone says nothing.
        if author or year or len(words(work.title)) >= 5:
            return True
    return False


def compare(claim: Claim, group: Sequence[Work]) -> tuple[list[Fact], list[Difference]]:
    """The facts that agree, and those that do not. A fact is right if one supplier says the same.
    What the claim does not say, or no supplier knows, is in neither, except for the first three."""
    whole = merged(group)
    agree: list[Fact] = []
    differ: list[Difference] = []

    def note(fact: Fact, same: bool, yours: str, theirs: str) -> None:
        if same:
            agree.append(fact)
        else:
            differ.append(
                Difference(fact=fact, yours=yours or NOT_KNOWN, theirs=theirs or NOT_KNOWN)
            )

    same = any(_same_title(t, w.title) for t in _titles(claim) for w in group)
    note("title", same, claim.title, whole.title)
    same = any(_same_authors(claim, w) for w in group)
    note("authors", same, _line(claim.authors), _line(whole.authors or whole.editors))
    same = claim.year is not None and claim.year in [w.year for w in group]
    note("year", same, str(claim.year or ""), str(whole.year or ""))
    if claim.doi and whole.doi:
        note("doi", claim.doi in [w.doi for w in group], claim.doi, whole.doi)
    venues = [w.venue for w in group if w.venue]
    if venues and claim.journal:
        same = any(same_journal(claim.journal, v) for v in venues)
        note("journal", same, claim.journal, venues[0])
    elif venues and claim.after and whole.type == "article":
        named = re.split(r"[.,;]", claim.after)[0].strip()
        same = any(same_journal(named, v) or _holds(claim.after, v) for v in venues)
        note("journal", same, named, venues[0])
    volumes, issues = [w.volume for w in group if w.volume], [w.issue for w in group if w.issue]
    if claim.volume and volumes:
        same = words(claim.volume) in [words(v) for v in volumes]
        note("volume", same, claim.volume, volumes[0])
    if claim.issue and issues:
        same = words(claim.issue) in [words(i) for i in issues]
        note("issue", same, claim.issue, issues[0])
    pages = [p for w in group for p in (w.pages, w.article_number) if p]
    if claim.pages and pages:
        note("pages", any(_same_pages(claim.pages, p) for p in pages), claim.pages, pages[0])
    return agree, differ


def _holds(text: str, name: str) -> bool:
    return f" {' '.join(words(name))} " in f" {' '.join(words(text))} "


def _line(authors: Sequence[Author]) -> str:
    names = [f"{a.family}, {a.given}" if a.given else a.family for a in authors[:20]]
    return "; ".join(names) + ("; and more" if len(authors) > 20 else "")


def _same_authors(claim: Claim, work: Work) -> bool:
    yours, theirs = claim.authors, work.authors or work.editors
    if not theirs and work.publisher:  # Reports often name only who published them.
        theirs = [Author(family=work.publisher, organisation=True)]
    if not yours or not theirs or len(yours) > len(theirs):
        return False
    if not claim.and_others:
        return len(yours) == len(theirs) and all(map(same_person, yours, theirs))
    if len(yours) == len(theirs):
        return False  # There are no others.
    if len(yours) == 20:  # APA names the first nineteen and the last one.
        theirs = [*theirs[:19], theirs[-1]]
    return all(map(same_person, yours, theirs))


def _same_pages(one: str, two: str) -> bool:
    a, b = _span(one), _span(two)
    return a[0] == b[0] and (a[1] == b[1] or not a[1] or not b[1])


def _span(pages: str) -> tuple[str, str]:
    """436-44 is short for 436-444."""
    first, _, last = re.sub(r"\s", "", re.sub("[\u2013\u2014]", "-", pages)).lower().partition("-")
    if last.isdigit() and first.isdigit() and len(last) < len(first):
        last = first[: len(first) - len(last)] + last
    return first, last
