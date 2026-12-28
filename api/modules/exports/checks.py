"""Checks a finished PDF against the page rules. The measuring is done in the sandbox."""

import re
from collections import Counter
from collections.abc import Callable, Iterator
from typing import Any

from pydantic import BaseModel, ConfigDict

from modules.documents.schemas import DocumentContent, Heading, Paragraph, Table
from modules.exports.builder import LINE
from modules.rule_pack.schemas import FormatRules

CM = 72 / 2.54
NEAR = 2.0
"""Points. Letters may lean a little over the edge, and Word rounds its sizes."""
SAME_WIDTH = {"Times New Roman": "LiberationSerif", "Arial": "LiberationSans"}
"""The PDF uses these. Their letters are exactly as wide, so the pages agree with Word."""
TABLE_SIZES = (9, 10)
FEW = 10


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")

    left: float
    right: float
    height: float
    size: float
    sizes: list[float]
    fonts: list[str]
    text: str
    missing: list[str]
    """Letters that the font does not have, so the page shows an empty box."""


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: float
    height: float
    lines: list[Line]
    pictures: list[tuple[float, float, float, float]]


class Measured(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pages: list[Page]


class Check(BaseModel):
    rule: str
    ok: bool
    wanted: Any
    found: Any
    pages: list[int] = []
    """The first few pages that break it, counted from 1 in the PDF."""


def _bad(pages: list[Page], broken: Callable[[Page], bool]) -> list[int]:
    return [n for n, page in enumerate(pages, 1) if broken(page)]


def _check(rule: str, wanted: Any, found: Any, bad: list[int]) -> Check:
    return Check(rule=rule, ok=not bad, wanted=wanted, found=found, pages=bad[:FEW])


def _cm(points: float) -> float:
    return round(points / CM, 2)


def _full(pages: list[Page], rules: FormatRules) -> Iterator[tuple[Line, float, float]]:
    """Lines of ordinary text that run on into the next one, with the gap to it and the width."""
    for page in pages:
        edge = page.width - rules.margin_right_cm * CM
        start = rules.margin_left_cm * CM
        for line, below in zip(page.lines, page.lines[1:], strict=False):
            ordinary = line.size == below.size == round(rules.font_size_pt, 1)
            reaches = line.right > start + 0.85 * (edge - start)
            listed = re.search(r"\.{5}", line.text + " " + below.text)
            if ordinary and reaches and not listed:
                yield line, line.height - below.height, edge


def check_pages(measured: Measured, rules: FormatRules, numbers: list[str]) -> list[Check]:
    pages = measured.pages
    bottom = rules.margin_bottom_cm * CM
    single = rules.font_size_pt * LINE
    full = list(_full(pages, rules))
    gaps = Counter(round(gap, 1) for _, gap, _ in full)
    gap = gaps.most_common(1)[0][0] if gaps else 0
    # A line at the end of a paragraph need not reach the edge, so only close ones count.
    ends = [edge - x.right for x, g, edge in full if abs(g - gap) <= 0.3]
    usual = Counter(round(e) for e in ends).most_common(1)[0][0] if ends else 0
    even = bool(ends) and sum(abs(e - usual) <= NEAR for e in ends) / len(ends) >= 0.8
    """Whether the lines end at the same place, wherever that is."""

    def body(page: Page) -> list[Line]:
        return [x for x in page.lines if x.height >= bottom - NEAR]

    def boxes(page: Page) -> list[tuple[float, float, float, float]]:
        """Left, bottom, right and top of everything above the page number."""
        text = [(x.left, x.height, x.right, x.height + 0.7 * x.size) for x in body(page)]
        return text + page.pictures

    def size(page: Page) -> tuple[float, float]:
        short, long = sorted((page.width, page.height))
        return _cm(short), _cm(long)

    paper = sorted((rules.paper_width_cm, rules.paper_height_cm))
    sizes = Counter(size(p) for p in pages)
    off = _bad(pages, lambda p: any(abs(a - b) > 0.05 for a, b in zip(size(p), paper, strict=True)))
    out = [_check("paper", paper, sizes.most_common(1)[0][0] if sizes else None, off)]

    def side(
        rule: str, wanted: float, most: float | None, space: Callable[[Page], float | None]
    ) -> None:
        """The empty space: never less than the rule, and on some page no more than `most` over."""
        found = [(n, s) for n, p in enumerate(pages, 1) if (s := space(p)) is not None]
        least = _cm(min((s for _, s in found), default=wanted * CM))
        bad = [n for n, s in found if s < wanted * CM - NEAR]
        if not bad and most is not None and found and least > wanted + _cm(most):
            bad = [found[0][0]]
        out.append(_check(rule, wanted, least, bad))

    side(
        "margin_left_cm",
        rules.margin_left_cm,
        NEAR if full else None,
        lambda p: min((b[0] for b in boxes(p)), default=None),
    )
    side(
        "margin_right_cm",
        rules.margin_right_cm,
        NEAR if even else None,
        lambda p: min((p.width - b[2] for b in boxes(p)), default=None),
    )
    side(
        "margin_top_cm",
        rules.margin_top_cm,
        2 * single * rules.line_spacing,
        lambda p: min((p.height - b[3] for b in boxes(p)), default=None),
    )

    def low(page: Page) -> list[Line]:
        return [x for x in page.lines if x.height < bottom - NEAR]

    # One line under the text is the page number. More than that is text that ran over.
    over = _bad(pages, lambda p: len(low(p)) > 1 or any(b[1] < bottom - NEAR for b in p.pictures))
    out.append(_check("margin_bottom_cm", rules.margin_bottom_cm, not over, over))

    printed = ["".join(x.text for x in low(p)) for p in pages]
    wrong = [n for n, (a, b) in enumerate(zip(printed, numbers, strict=True), 1) if a != b]
    out.append(_check("page_numbers", numbers[-1:], printed[-1:], wrong))

    family = SAME_WIDTH[rules.font]

    def strange(line: Line) -> set[str]:
        return {f for f in line.fonts if f.split("-")[0] != family} | set(line.missing)

    others = sorted({one for p in pages for x in p.lines for one in strange(x)})[:FEW]
    bad = _bad(pages, lambda p: any(strange(x) for x in p.lines))
    out.append(_check("font", rules.font, others or rules.font, bad))

    allowed = {rules.font_size_pt, rules.font_size_pt + 2, *TABLE_SIZES}

    def fits(one: float) -> bool:
        # Raised and lowered letters are smaller: 58% in LibreOffice.
        return any(abs(one - a * part) <= 0.15 for a in allowed for part in (1, 0.58))

    odd = sorted({s for p in pages for x in p.lines for s in x.sizes if not fits(s)})
    bad = _bad(pages, lambda p: any(not fits(s) for x in p.lines for s in x.sizes))
    out.append(_check("font_size_pt", rules.font_size_pt, odd or rules.font_size_pt, bad))

    if gaps:
        found = round(gap / single, 2)
        same = abs(gap - single * rules.line_spacing) <= 0.3
        out.append(Check(rule="line_spacing", ok=same, wanted=rules.line_spacing, found=found))
        if rules.justify:
            out.append(Check(rule="justify", ok=even, wanted=True, found=even))
    return out


def count_words(content: DocumentContent) -> tuple[int, int | None]:
    """Words in the body, and in the abstract if there is one."""
    total, abstract = 0, None
    inside = False
    for part in content.sections:
        for block in part.blocks:
            text = ""
            if isinstance(block, Heading):
                inside = re.sub(r"[^a-z]", "", block.text.lower()) in ("abstract", "ikisiri")
                abstract = 0 if inside and abstract is None else abstract
                text = block.text
            elif isinstance(block, Paragraph):
                text = "".join(r.text for r in block.runs)
                if inside:
                    abstract = (abstract or 0) + len(text.split())
            elif isinstance(block, Table):
                text = " ".join(c.text for row in block.rows for c in row)
            if part.part == "body":
                total += len(text.split())
    return total, abstract


def check_length(
    limits: dict[str, Any], pages: int, words: int, abstract: int | None
) -> list[Check]:
    """`pages` and `words` are those of the body, without the front pages."""
    out: list[Check] = []
    for rule, found in (("most_pages", pages), ("most_words", words), ("abstract_words", abstract)):
        if rule in limits and found is not None:
            most = limits[rule]
            out.append(Check(rule=rule, ok=found <= most, wanted=most, found=found))
    if "least_pages" in limits:
        least = limits["least_pages"]
        out.append(Check(rule="least_pages", ok=pages >= least, wanted=least, found=pages))
    return out
