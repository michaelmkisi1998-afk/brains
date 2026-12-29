import pytest

from modules.audit import rules
from modules.audit.schemas import WeakPoint

LIST = [
    "Mushi, J., & Ally, H. (2019). Water in Dodoma. Journal of Water, 4(2), 1-9.",
    "World Health Organization. (2022). Drinking water.",
    "Kessy, P. (2021). Wells. Dar es Salaam University Press.",
]


def test_citations_are_found_in_each_common_form() -> None:
    text = (
        "Wells are dry (Mushi & Ally, 2019; Kessy, 2021). Mushi et al. (2019) agree. "
        "It is known (World Health Organization, 2022). See (Table 2, 2020) and (May, 2021)."
    )
    assert set(rules.cited(text)) == {
        ("Mushi", "2019"),
        ("Kessy", "2021"),
        ("World Health Organization", "2022"),
    }


def test_a_citation_without_an_entry_is_found() -> None:
    assert rules.unlisted("As shown (Mushi & Ally, 2019; WHO, 2022).", LIST) == []
    assert rules.unlisted("As shown (Komba, 2018).", LIST) == ["Komba, 2018"]
    assert rules.unlisted("The year is wrong (Kessy, 2020).", LIST) == ["Kessy, 2020"]


def point(**other: object) -> WeakPoint:
    base: dict[str, object] = {
        "category": "problem",
        "severity": "major",
        "certainty": "definite",
        "title": "The size of the problem is missing",
        "explanation": "No number is given.",
        "why_it_matters": "An examiner will ask.",
        "recommendation": "Add one.",
        "section_id": "s1",
        "paragraph": 1,
        "quote": "wells are dry",
        "component_ids": [],
    }
    return WeakPoint.model_validate(base | other)


SECTIONS = {"s1": ("The problem\n[1] Most wells are dry in 12 villages.", 1)}


@pytest.mark.parametrize(
    ("other", "good"),
    [
        ({}, True),
        ({"quote": "Wells  are DRY"}, True),
        ({"quote": "wells are full"}, False),
        ({"section_id": "s2"}, False),
        ({"paragraph": 7}, True),
        ({"paragraph": 7, "quote": None}, False),
        ({"component_ids": ["c9"]}, False),
        ({"section_id": None, "paragraph": None, "quote": None}, True),
        ({"explanation": "Only 12 villages are named."}, True),
        ({"explanation": "Only 45 villages are named."}, False),
    ],
)
def test_a_weak_point_must_match_the_text(other: dict[str, object], good: bool) -> None:
    assert (rules.faults(point(**other), SECTIONS, {"c1"}) == []) is good


def test_numbers_that_a_solution_brings_in_are_named() -> None:
    assert rules.new_numbers("We need 384 people from 12 villages.", "In 12 villages.") == ["384"]
