"""The page rules, measured on a real PDF. A check that never says no proves nothing."""

import json
from pathlib import Path
from typing import Any

import pytest

from core.sandbox import measure_pdf
from modules.documents.schemas import (
    Block,
    Cell,
    DocumentContent,
    Heading,
    Paragraph,
    Run,
    Section,
    Table,
)
from modules.exports.checks import Check, Measured, check_length, check_pages, count_words
from modules.exports.render import Export, export
from modules.rule_pack.schemas import FormatRules

WORDS = [
    *("women", "in", "village", "walk", "far", "to", "fetch", "water"),
    *("during", "the", "dry", "season", "when", "wells", "are", "empty"),
]
# Mixed, so that lines do not end at the same place by accident.
LONG = " ".join(WORDS[(n * n + n // 7) % len(WORDS)] for n in range(192)) + " "
TABLE = Table(
    columns=2, rows=[[Cell(text="Dry"), Cell(text="Wet")], [Cell(text="1"), Cell(text="2")]]
)
FRONT: list[Block] = [Heading(level=1, text="ABSTRACT"), Paragraph(runs=[Run(text=LONG)])]
BODY: list[Block] = [
    Heading(level=1, text="CHAPTER ONE"),
    *(Paragraph(runs=[Run(text=LONG), Run(text="2", raised=True)]) for _ in range(6)),
    TABLE,
]
WIDE: list[Block] = [Paragraph(runs=[Run(text=LONG)])]
CONTENT = DocumentContent(
    sections=[
        Section(part="front", blocks=FRONT),
        Section(part="body", blocks=BODY),
        Section(part="body", sideways=True, blocks=WIDE),
    ]
)
PACKS = Path(__file__).parents[1] / "rule_pack" / "packs"
Made = tuple[Export, Measured]


def format_of(school: str | None) -> FormatRules:
    """Straight from the data, not through the code that the app uses to choose a rule."""
    rules: dict[str, Any] = {}
    for name in ("common", school) if school else ("common",):
        pack = json.loads((PACKS / f"{name}.json").read_text(encoding="utf-8"))
        for fits in ("all", "dissertation"):
            rules |= {r["key"]: r["value"] for r in pack["rules"] if r["applies_to"] == fits}
    return FormatRules.model_validate({k: rules[k] for k in FormatRules.model_fields})


def make(rules: FormatRules, content: DocumentContent = CONTENT) -> Made:
    done = export(content, rules)
    return done, Measured.model_validate_json(measure_pdf(done.pdf))


def failed(checks: list[Check]) -> set[str]:
    return {c.rule for c in checks if not c.ok}


# These three differ in margins and line spacing.
@pytest.mark.sandbox
@pytest.mark.parametrize("school", [None, "cuhas", "aru"])
def test_an_export_follows_every_page_rule(school: str | None) -> None:
    rules = format_of(school)
    done, measured = make(rules)
    checks = check_pages(measured, rules, done.numbers)
    assert failed(checks) == set()
    assert len(checks) == 10
    assert (done.numbers[0], done.numbers[done.front]) == ("i", "1")


def test_the_schools_in_the_test_really_differ() -> None:
    seen = {
        (r.margin_left_cm, r.margin_right_cm, r.line_spacing)
        for r in map(format_of, (None, "cuhas", "aru"))
    }
    assert seen == {(4.0, 2.5, 1.5), (3.81, 2.54, 2.0), (2.5, 2.5, 1.5)}


@pytest.fixture(scope="module")
def common() -> Made:
    return make(format_of(None))


@pytest.mark.sandbox
@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"margin_left_cm": 4.5}, "margin_left_cm"),
        ({"margin_left_cm": 3.5}, "margin_left_cm"),
        ({"margin_right_cm": 3.0}, "margin_right_cm"),
        ({"margin_right_cm": 2.0}, "margin_right_cm"),
        ({"margin_top_cm": 4.0}, "margin_top_cm"),
        ({"margin_top_cm": 1.0}, "margin_top_cm"),
        ({"margin_bottom_cm": 4.0}, "margin_bottom_cm"),
        ({"line_spacing": 2.0}, "line_spacing"),
        ({"line_spacing": 1.4}, "line_spacing"),
        ({"font": "Arial"}, "font"),
        ({"font_size_pt": 11}, "font_size_pt"),
        ({"paper_width_cm": 17, "paper_height_cm": 24}, "paper"),
    ],
)
def test_a_broken_rule_is_found(common: Made, change: dict[str, Any], expected: str) -> None:
    """The PDF follows the common rules, so it breaks a rule that is set to something else."""
    done, measured = common
    wrong = format_of(None).model_copy(update=change)
    assert expected in failed(check_pages(measured, wrong, done.numbers))


@pytest.mark.sandbox
def test_wrong_page_numbers_are_found_with_their_page(common: Made) -> None:
    done, measured = common
    numbers = [*done.numbers[:-1], "99"]
    checks = {c.rule: c for c in check_pages(measured, format_of(None), numbers)}
    assert (checks["page_numbers"].ok, checks["page_numbers"].pages) == (False, [len(numbers)])


@pytest.mark.sandbox
def test_text_that_is_not_justified_is_found() -> None:
    done, measured = make(format_of(None).model_copy(update={"justify": False}))
    assert failed(check_pages(measured, format_of(None), done.numbers)) == {"justify"}


@pytest.mark.sandbox
def test_letters_that_the_font_does_not_have_are_found() -> None:
    text = [*BODY[:1], Paragraph(runs=[Run(text=LONG + "ng\u2019ombe \u2013 café ≥ 5 水")])]
    strange = DocumentContent(sections=[Section(part="body", blocks=text)])
    done, measured = make(format_of(None), strange)
    broken = [c for c in check_pages(measured, format_of(None), done.numbers) if not c.ok]
    assert [(c.rule, c.found, c.pages) for c in broken] == [("font", ["水"], [1])]


def test_words_are_counted() -> None:
    each = 192
    # By hand: 2 words of heading, 6 paragraphs with a "2" stuck on, 4 cells and the wide page.
    assert len(LONG.split()) == each
    words, abstract = count_words(CONTENT)
    assert abstract == each
    assert words == 2 + 6 * (each + 1) + 4 + each


def test_length_limits() -> None:
    limits = {"most_pages": 20, "least_pages": 5, "most_words": 100, "abstract_words": 300}
    assert failed(check_length(limits, 20, 100, 300)) == set()
    assert failed(check_length(limits, 21, 101, 301)) == {
        *("most_pages", "most_words", "abstract_words")
    }
    assert failed(check_length(limits, 4, 1, None)) == {"least_pages"}
    assert check_length({}, 500, 1, 1) == []


def test_what_the_sandbox_says_is_checked() -> None:
    with pytest.raises(ValueError, match="extra"):
        Measured.model_validate_json(json.dumps({"pages": [], "more": 1}))
