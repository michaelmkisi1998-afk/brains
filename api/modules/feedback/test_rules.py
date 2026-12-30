from time import perf_counter

import pytest

from modules.feedback.rules import alike, difference, separate, words_of


@pytest.mark.parametrize(
    ("pasted", "wanted"),
    [
        ("1. Improve the title.\n2) Align objective two\nwith question two.\n\n3 wells is too few.",
         ["Improve the title.", "Align objective two with question two. 3 wells is too few."]),
        ("- One.\n• Two.\n* Three.", ["One.", "Two.", "Three."]),
        ("(a) One.\r\nb) Two.", ["One.", "Two."]),
        ("First line\ngoes on.\n\nSecond.", ["First line goes on.", "Second."]),
        ("One.\nTwo.\n", ["One.", "Two."]),
        ("   \n\n", []),
    ],
)  # fmt: skip
def test_pasted_comments_are_taken_apart(pasted: str, wanted: list[str]) -> None:
    assert separate(pasted) == wanted


def test_a_comment_like_an_old_one_is_noticed() -> None:
    texts = {1: "Improve the problem statement.", 4: "Explain the sampling technique you used."}
    old = {n: words_of(text) for n, text in texts.items()}
    assert alike("Please explain your sampling technique", old) == 4
    assert alike("The problem statement: improve it", old) == 1
    assert alike("Check the page numbers", old) is None
    assert alike("the", old) is None


def test_only_changed_paragraphs_are_named() -> None:
    before = ["Heading", "Same.", "Old words.", "Also same."]
    after = ["Heading", "Same.", "New words.", "One more.", "Also same."]
    assert difference(before, after) == (["Old words."], ["New words.", "One more."])
    assert difference(before, before) == ([], [])


def test_a_changed_paragraph_is_found_in_a_very_long_section() -> None:
    before = [*["Same."] * 2500, *(f"Old {n}" for n in range(1000)), *["Same."] * 1500]
    after = [*["Same."] * 2500, *(f"New {n}" for n in range(1000)), *["Same."] * 1500]
    gone, new = difference(before, after)
    assert (len(gone), new[0]) == (1000, "New 0")


def test_hostile_text_takes_no_longer_than_other_text() -> None:
    began = perf_counter()
    assert separate("a" + "\n" * 99_999) == ["a"]
    same = ["x"] * 5000
    assert difference([*same, "a", *same], [*same, "b", *same]) == (["a"], ["b"])
    assert difference(["a", *same, "b"], ["c", *same[:-1], "d"]) == (["a", "x", "b"], ["c", "d"])
    assert perf_counter() - began < 5
