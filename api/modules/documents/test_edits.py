from time import perf_counter

import pytest

from modules.documents.edits import Edit, apply_edits, numbered, text_of
from modules.documents.schemas import Paragraph, Run, SavedBlock, Table


def para(*runs: Run, **other: object) -> Paragraph:
    return Paragraph.model_validate({"runs": list(runs), **other})


FIRST = para(Run(text="Water is "), Run(text="far", italic=True), Run(text=" from homes."))
SECOND = para(Run(text="Wells are dry."), marker="1.")
GRID = Table.model_validate({"columns": 2, "rows": [[{"text": "Year"}, {"text": "Wells"}]]})
BLOCKS: list[SavedBlock] = [FIRST, SECOND, GRID]


def edit(n: int, action: str, text: str = "") -> Edit:
    return Edit.model_validate({"paragraph": n, "action": action, "text": text})


def words(blocks: list[SavedBlock]) -> list[str]:
    return [text_of(b) if isinstance(b, Paragraph) else "table" for b in blocks]


def test_every_block_has_a_number() -> None:
    assert numbered(BLOCKS) == (
        "[1] Water is far from homes.\n[2] 1. Wells are dry.\n[3] (table) \nYear | Wells"
    )


def test_words_that_stay_keep_their_italics() -> None:
    [new, *_] = apply_edits(BLOCKS, [edit(1, "replace", "Water is far from most homes.")])
    assert isinstance(new, Paragraph)
    assert [(r.text, bool(r.italic)) for r in new.runs] == [
        ("Water is ", False),
        ("far", True),
        (" from most homes.", False),
    ]


def test_places_are_counted_before_any_change() -> None:
    changes = [
        edit(0, "insert_after", "First."),
        edit(1, "remove"),
        edit(1, "insert_after", "Between."),
        edit(2, "replace", "1. Wells are full."),
    ]
    assert words(apply_edits(BLOCKS, changes)) == [
        "First.",
        "Between.",
        "Wells are full.",
        "table",
    ]
    assert words(BLOCKS)[0] == "Water is far from homes.", "The old text is not touched"


@pytest.mark.parametrize(
    ("bad", "why"),
    [
        ([edit(9, "replace", "x")], "no paragraph 9"),
        ([edit(0, "remove")], "no paragraph 0"),
        ([edit(3, "replace", "x")], "not a paragraph"),
        ([edit(1, "replace", "  ")], "empty"),
        ([edit(1, "replace", "x"), edit(1, "remove")], "twice"),
    ],
)
def test_an_edit_that_does_not_fit_is_refused(bad: list[Edit], why: str) -> None:
    with pytest.raises(ValueError, match=why):
        apply_edits(BLOCKS, bad)


def test_a_paragraph_of_equal_words_does_not_hold_up_the_worker() -> None:
    old = para(Run(text="a " * 5000), Run(text="end", bold=True))
    began = perf_counter()
    [new] = apply_edits([old], [edit(1, "replace", "b " + "a " * 4000 + "c end")])
    assert perf_counter() - began < 5
    assert isinstance(new, Paragraph)
    assert (new.runs[-1].text, new.runs[-1].bold) == ("end", True)


def test_a_letter_that_cannot_be_saved_is_left_out() -> None:
    [new] = apply_edits([FIRST], [edit(1, "replace", "Wells\x00 are dry.")])
    assert words([new]) == ["Wells are dry."]
