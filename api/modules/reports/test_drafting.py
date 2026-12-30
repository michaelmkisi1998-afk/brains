from uuid import UUID

import pytest

from modules.reports.drafting import faults, linked
from modules.reports.parts import PARTS

DRY, RAIN = UUID(int=1), UUID(int=2)
SOURCES = {
    DRY: "Komba (2020). Dry wells. Abstract: 40% of the 125 wells were dry in the long season.",
    RAIN: "Ally (2021). Rain. Abstract: Rain fell on 31 days.",
}
STUDY = "The study asks 384 people in Dodoma."


@pytest.mark.parametrize(
    ("text", "fault"),
    [
        (f"Of 125 wells, 40% were dry [[ref:{DRY}]].", None),
        ("The study will ask 384 people.", None),
        (
            f"As [[name:{DRY}]] says, wells dry up, and it rained on 31 days [[ref:{RAIN}]].",
            None,
        ),
        (f"Wells were \u201cdry in the long season\u201d [[ref:{DRY}]].", None),
        (f"[[name:{DRY}]] saw that 40% were dry [[ref:{DRY}]].", "cited twice"),
        ("Of the wells, 40% were dry.", "has the number 40"),
        (f"Of the wells, 40% were dry [[ref:{RAIN}]].", "has the number 40"),
        (f"Of the wells, 73% were dry [[ref:{DRY}]].", "has the number 73"),
        (f"Wells are dry [[ref:{UUID(int=5)}]].", "not in the material"),
        ("Wells are dry [[ref:Komba 2020]].", "not in the material"),
        ("Wells are dry (Komba, 2020).", "by the ID of the source"),
        ("Wells are dry [[Komba]].", "not written as"),
        (f"Wells are \u201cempty for most of the year\u201d [[ref:{DRY}]].", "quotation"),
        ("", "empty"),
    ],
)
def test_nothing_without_a_source_gets_through(text: str, fault: str | None) -> None:
    found = faults([text], STUDY, SOURCES)
    assert (not found) if fault is None else any(fault in line for line in found), found


def test_an_id_becomes_a_real_citation() -> None:
    text = f"Dry [[ref:{DRY};ref:{RAIN}]]. [[name:{RAIN}]] agrees."
    seen: list[int] = []

    def look(cite: object, before: object) -> list[object]:
        seen.append(len(list(before)))  # pyright: ignore[reportArgumentType, reportUnknownArgumentType]
        return []

    out = linked(text, look)  # pyright: ignore[reportArgumentType]
    assert [r.text for r in out.runs] == ["Dry ", ". ", " agrees."]
    assert seen == [2, 3], "Each one knows what was cited before it"


def test_every_part_says_what_it_needs() -> None:
    assert all(part.needs and part.guidance for part in PARTS.values())
