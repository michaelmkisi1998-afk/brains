"""What code can check exactly, so no AI is asked: citations against the reference list, and
lengths. Also how an AI answer is compared with the text it speaks about."""

import re
from collections.abc import Iterable, Sequence

from modules.audit.schemas import Finding, WeakPoint
from modules.documents.schemas import Paragraph
from modules.documents.service import blocks_of

REFERENCES = re.compile(
    r"^[\W\d]*(list of )?(references|bibliography|works cited|marejeo)\W*$", re.I
)
ABSTRACT = re.compile(r"^[\W\d]*(abstract|ikisiri)\W*$", re.I)
# Every repeat has an end, and a name starts only where a word starts. Without both, a page of
# "A-A-A-A" would keep the worker busy for hours.
_NAME = r"(?<![\w'\u2019\-])[A-Z][\w'\u2019\-]{1,40}"
_WHO = rf"{_NAME}(?: (?:{_NAME}|of|for|the|and|de|van|von|der)){{0,12}}?"
_MORE = rf"(?:,? et al\.?|(?:, {_NAME}){{0,10}},? (?:&|and) {_NAME})"
_YEAR = r"((?:19|20)\d\d)[a-z]?"
_IN_BRACKETS = re.compile(rf"^(?:see |e\.g\.,? |cf\. )?({_WHO})(?:{_MORE})?,? {_YEAR}")
_IN_TEXT = re.compile(rf"({_NAME})(?:{_MORE}) \({_YEAR}")
MOST_CITED = 3000
"""Different sources that are looked for in the reference list."""
MOST_OF_A_LINE = 2000
"""Letters of one entry that are read. Its authors and year are at the start."""
NOT_NAMES = {
    *("january", "february", "march", "april", "may", "june", "july", "august", "september"),
    *("october", "november", "december", "table", "figure", "chapter", "section", "appendix"),
    *("since", "from", "in", "between", "source", "year", "act", "version", "accessed", "until"),
}


def plain(text: str) -> str:
    """For comparing: no difference in spaces, letter size or the shape of quotation marks."""
    text = re.sub("[\u2018\u2019]", "'", re.sub("[\u201c\u201d]", '"', text))
    return " ".join(re.sub("[\u2013\u2014]", "-", text).lower().split())


def cited(text: str) -> list[tuple[str, str]]:
    """(first author, year) for each citation such as (Mushi & Ally, 2019) or Mushi et al. (2019)"""
    found: dict[tuple[str, str], None] = {}
    for inside in re.findall(r"\(([^()]{4,400})\)", text):
        for one in inside.split(";"):
            if match := _IN_BRACKETS.match(one.strip()):
                found[match[1], match[2]] = None
    for match in _IN_TEXT.finditer(text):
        found[match[1], match[2]] = None
    return [(who, year) for who, year in found if who.split()[0].lower() not in NOT_NAMES]


def _authors(lines: Iterable[str], years: set[str]) -> dict[str, tuple[set[str], str]]:
    """For each year, the words that stand before it in the list, and their first letters."""
    words: dict[str, set[str]] = {}
    initials: dict[str, list[str]] = {}
    for line in lines:
        entry = line[:MOST_OF_A_LINE]
        for year in set(re.findall(r"(?=((?:19|20)\d\d))", entry)) & years:
            before = entry.partition(year)[0]
            for word in re.findall(r"[\w'\-]+", plain(before)):
                words.setdefault(year, set()).update((word.strip("'-"), *re.split("['-]", word)))
            letters = "".join(w[0] for w in re.findall(_NAME, before))
            initials.setdefault(year, []).append(letters)
    return {year: (words.get(year, set()), " ".join(some)) for year, some in initials.items()}


def unlisted(text: str, reference_lines: Sequence[str]) -> list[str]:
    """Citations that the reference list does not have."""
    named = cited(text)[:MOST_CITED]
    listed = _authors(reference_lines, {year for _, year in named})
    out: list[str] = []
    for who, year in named:
        words, initials = listed.get(year, (set[str](), ""))
        if plain(who.split()[0]) not in words and who not in initials:
            out.append(f"{who}, {year}")
    return out


def lines_of(sections: Sequence[tuple[str, int, Sequence[object]]]) -> list[str]:
    """The reference list, one line for each source. It may have headings of its own inside."""
    out: list[str] = []
    level = 0
    for heading, depth, content in sections:
        if REFERENCES.match(heading):
            level = depth
        elif level and depth <= level:
            level = 0
        if level:
            for block in blocks_of(list(content)):
                if isinstance(block, Paragraph):
                    out.append("".join(r.text for r in block.runs))
    return [line for line in out if line.strip()]


def check_references(text: str, reference_lines: Sequence[str]) -> list[Finding]:
    """`text` is everything but the reference list."""
    named = cited(text)
    if not named:
        return []
    if not reference_lines:
        return [
            Finding(
                category="references",
                severity="critical",
                certainty="definite",
                title="There is no reference list",
                explanation=f"The text cites {len(named)} sources, but no part of it lists them.",
                why_it_matters="A reader cannot find or check a source that is not listed.",
                recommendation="Add a section called References that lists every source you cite.",
            )
        ]
    out: list[Finding] = []
    if missing := unlisted(text, reference_lines):
        some = "; ".join(missing[:15]) + (" and more" if len(missing) > 15 else "")
        out.append(
            Finding(
                category="references",
                severity="major",
                certainty="definite",
                title="Some citations are not in the reference list",
                explanation=f"BRAINS could not find these in your reference list: {some}.",
                why_it_matters="Examiners compare the two, and a missing source looks invented.",
                recommendation="Add each source to the list, or correct its name or year.",
            )
        )
    text = plain(text)
    unused = [line for line in reference_lines if _surname(line) and _surname(line) not in text]
    if unused:
        some = "; ".join(line[:80] for line in unused[:8])
        out.append(
            Finding(
                category="references",
                severity="minor",
                certainty="recommendation",
                title="Some listed sources are never cited",
                explanation=f"These are in the list, but BRAINS found no citation: {some}.",
                why_it_matters="The list should hold only what the text uses.",
                recommendation="Cite each one where you used it, or take it out of the list.",
            )
        )
    return out


def _surname(line: str) -> str:
    match = re.match(rf"\W*(?:\d+\W+)?({_NAME})", line)
    return plain(match[1]) if match and re.search(r"(19|20)\d\d", line) else ""


def check_abstract(words: int, most: int | None) -> list[Finding]:
    if not most or words <= most:
        return []
    return [
        Finding(
            category="format",
            severity="moderate",
            certainty="definite",
            title="The abstract is too long",
            explanation=f"It has {words} words, and the rule is at most {most}.",
            why_it_matters="Universities return work whose abstract is over the limit.",
            recommendation=f"Shorten it by at least {words - most} words.",
        )
    ]


NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def new_numbers(text: str, material: str) -> list[str]:
    """Numbers that the material does not have. Single digits are only counting words."""
    return sorted(n for n in numbers(text) - numbers(material) if len(n) > 1)


def faults(point: WeakPoint, sections: dict[str, tuple[str, int]], parts: set[str]) -> list[str]:
    """`sections` has each section's text and number of paragraphs. Empty if it can be trusted."""
    out: list[str] = []
    if point.section_id is None:
        if point.quote:
            out.append(f'"{point.title}" quotes the text, so it needs the section_id')
    elif point.section_id not in sections:
        out.append(f'"{point.title}" names a section_id that is not in the material')
    else:
        text, blocks = sections[point.section_id]
        if point.quote:  # It says the place better than a counted number, so that one may be wrong.
            if plain(point.quote).strip(' ".') not in plain(text):
                out.append(f'"{point.title}" has a quote that is not word for word in that section')
        elif point.paragraph is not None and not 1 <= point.paragraph <= max(blocks, 1):
            out.append(f'"{point.title}" names a paragraph that is not in that section')
    out += [f"There is no component {c}" for c in point.component_ids if c not in parts]
    whole = "\n".join(text for text, _ in sections.values())
    if made_up := new_numbers(f"{point.title} {point.explanation}", whole):
        out.append(f'"{point.title}" has numbers that are not in the text: {", ".join(made_up)}')
    return out
