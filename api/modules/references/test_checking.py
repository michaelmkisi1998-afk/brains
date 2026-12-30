import pytest
from pydantic import SecretStr

from modules.references import web
from modules.references.checking import check_details, check_written
from modules.references.reading import read
from modules.references.replies_for_tests import (
    CROSSREF,
    DEEP,
    DEEP_CROSSREF,
    DEEP_OPENALEX,
    DEEP_SCHOLAR,
    ILEAL_CROSSREF,
    ILEAL_OPENALEX,
    OPENALEX,
    SCHOLAR,
    World,
    crossref,
    openalex,
)
from modules.references.schemas import Author, Details
from modules.references.web import NoAnswer, Reply, ScholarSettings

APA = (
    "LeCun, Y., Bengio, Y., & Hinton, G. (2015). Deep learning. Nature, 521(7553), 436\u2013444. "
    "https://doi.org/10.1038/nature14539"
)
VANCOUVER = (
    "1. LeCun Y, Bengio Y, Hinton G. Deep learning. Nature. 2015;521(7553):436-44. "
    "doi: 10.1038/nature14539"
)
WELLS = crossref(
    "10.5555/wells.1",
    "Water points and school attendance in rural Dodoma",
    2019,
    [("Juma", "Mushi"), ("Hawa", "Ally")],
    volume="4",
    issue="2",
    page="1-9",
    **{"container-title": ["Journal of Water"]},
)
DOWN = Reply(500)


def no_wait(seconds: float) -> None: ...


@pytest.fixture(autouse=True)
def plain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web.time, "sleep", no_wait)
    monkeypatch.setattr(web, "GAPS", dict.fromkeys(web.GAPS, 0.0))
    empty = ScholarSettings(
        openalex_key=SecretStr(""),
        semantic_scholar_key=SecretStr(""),
        crossref_contact=SecretStr(""),
    )
    monkeypatch.setattr(web, "settings", lambda: empty)


def world(**wrong: Reply | Exception) -> World:
    hosts = {"openalex": OPENALEX, "crossref": CROSSREF, "scholar": SCHOLAR}
    return World(
        [DEEP_OPENALEX, ILEAL_OPENALEX],
        [DEEP_CROSSREF, WELLS, ILEAL_CROSSREF],
        [DEEP_SCHOLAR],
        {hosts[name]: reply for name, reply in wrong.items()},
    )


@pytest.mark.parametrize(
    "text",
    [
        APA,
        VANCOUVER,
        APA.partition(" https")[0],
        VANCOUVER.partition(" doi")[0],
        "LeCun, Y., Bengio, Y. and Hinton, G. (2015) 'Deep learning', Nature, 521, pp. 436-444.",
        "LeCun, Y. et al. (2015). Deep learning. Nature, 521, 436.",
    ],
)
def test_a_real_reference_is_verified_in_each_common_form(text: str) -> None:
    got = check_written(text, world().suppliers)
    assert (got.answer, got.differences) == ("verified", [])
    assert got.work is not None
    assert got.work.doi == DEEP
    assert got.agree[:3] == ["title", "authors", "year"]


@pytest.mark.parametrize(
    ("old", "new", "fact", "yours", "theirs"),
    [
        ("(2015)", "(2019)", "year", "2019", "2015"),
        ("(2015)", "(n.d.)", "year", "not recorded", "2015"),
        (
            "Deep learning.",
            "Deep learning for cows.",
            "title",
            "Deep learning for cows",
            "Deep learning",
        ),
        ("Deep learning.", "Deep learning? For cows.", "title", "Deep learning?", "Deep learning"),
        ("Nature,", "Science,", "journal", "Science", "Nature"),
        ("521(", "522(", "volume", "522", "521"),
        ("(7553)", "(7554)", "issue", "7554", "7553"),
        ("436\u2013444", "436\u2013445", "pages", "436\u2013445", "436-444"),
    ],
)
def test_it_says_exactly_what_differs(
    old: str, new: str, fact: str, yours: str, theirs: str
) -> None:
    assert old in APA
    got = check_written(APA.replace(old, new), world().suppliers)
    assert got.answer == "different"
    first = got.differences[0]
    assert (first.fact, first.yours, first.theirs) == (fact, yours, theirs)
    assert fact == "title" or len(got.differences) == 1


@pytest.mark.parametrize(
    "who",
    [
        "LeCun, Y., & Bengio, Y.",
        "LeCun, Y., Bengio, Y., Hinton, G., & Mushi, J.",
        "Bengio, Y., LeCun, Y., & Hinton, G.",
        "LeCun, Z., Bengio, Y., & Hinton, G.",
        "Hinton, G., et al.",
        "Mushi, J.",
    ],
)
def test_wrong_authors_are_a_difference(who: str) -> None:
    text = APA.replace("LeCun, Y., Bengio, Y., & Hinton, G.", who)
    got = check_written(text, world().suppliers)
    assert got.answer == "different"
    assert [d.fact for d in got.differences] == ["authors"]
    assert got.differences[0].theirs == "LeCun, Yann; Bengio, Yoshua; Hinton, Geoffrey"


@pytest.mark.parametrize(
    "text",
    [
        "Mushi, J. (2021). Wells and dreams in Iringa. Journal of Water, 9(1), 1-9.",
        "LeCun, Y., Bengio, Y., & Hinton, G. (2015). Cows of the south. Nature, 521, 1-9.",
        "Kessy P. Deep learning. Afr J Cows. 2003;1(1):1-2.",
        "Mushi, J. (2021). Wells and dreams. Water, 9(1), 1-9. https://doi.org/10.5555/made.up",
        "https://doi.org/10.5555/made.up",
    ],
)
def test_a_made_up_reference_is_not_found(text: str) -> None:
    got = check_written(text, world().suppliers)
    assert got.answer == "not_found"
    assert got.work is None


def test_a_real_doi_on_another_work_is_never_verified() -> None:
    made_up = f"Mushi, J. (2021). Wells and dreams in Iringa. Water, 9(1), 1-9. doi:{DEEP}"
    got = check_written(made_up, world().suppliers)
    assert got.answer == "different"
    assert got.work is not None
    assert got.work.title == "Deep learning"
    assert {"title", "authors", "year"} <= {d.fact for d in got.differences}
    assert "belongs to another work" in got.explanation


@pytest.mark.parametrize("doi", [DEEP, "10.5555/made.up"])
def test_a_wrong_doi_on_a_real_reference_is_named_with_the_right_one(doi: str) -> None:
    text = (
        "Mushi, J., & Ally, H. (2019). Water points and school attendance in rural Dodoma. "
        f"Journal of Water, 4(2), 1-9. https://doi.org/{doi}"
    )
    got = check_written(text, world().suppliers)
    assert got.answer == "different"
    assert [(d.fact, d.yours, d.theirs) for d in got.differences] == [
        ("doi", doi, "10.5555/wells.1")
    ]


def test_a_doi_that_nobody_knows_does_not_ride_along_with_a_real_work() -> None:
    copy = openalex("W1", None, "Water points and school attendance", 2019, ["Juma Mushi"])
    text = "Mushi, J. (2019). Water points and school attendance. doi:10.5555/made.up"
    got = check_written(text, World([copy]).suppliers)
    assert [(d.fact, d.theirs) for d in got.differences] == [("doi", "not recorded")]
    got = check_written(text, World([copy], wrong={CROSSREF: DOWN}).suppliers)
    assert got.answer == "could_not_check"


@pytest.mark.parametrize("who", ["openalex", "crossref"])
@pytest.mark.parametrize(
    "fault", [DOWN, NoAnswer("slow"), Reply(429, headers={"retry-after": "60"})]
)
def test_silence_is_not_a_no(who: str, fault: Reply | Exception) -> None:
    text = "Mushi, J. (2021). Wells and dreams in Iringa. Water, 9(1), 1-9."
    for asked in (text, f"{text} doi:10.5555/made.up", "10.5555/made.up"):
        got = check_written(asked, world(**{who: fault}).suppliers)
        assert got.answer == "could_not_check"
        assert [m.supplier for m in got.missing] == [who]


def test_semantic_scholar_is_not_needed_for_a_no_nor_for_a_yes() -> None:
    suppliers = world(scholar=Reply(429)).suppliers
    assert check_written("10.5555/made.up", suppliers).answer == "not_found"
    got = check_written(APA, suppliers)
    assert got.answer == "verified"
    assert [m.supplier for m in got.missing] == ["semantic_scholar"]


def test_a_retracted_work_is_real_and_carries_a_warning() -> None:
    text = (
        "Wakefield, A. J., & Murch, S. H. (1998). Ileal-lymphoid-nodular hyperplasia, non-specific "
        "colitis, and pervasive developmental disorder in children. The Lancet, 351(9103), 637-641."
    )
    got = check_written(text, world().suppliers)
    assert (got.answer, got.retracted) == ("verified", True)
    assert "retracted" in got.explanation
    only = World(scholar=[DEEP_SCHOLAR], wrong={OPENALEX: DOWN, CROSSREF: DOWN})
    got = check_written(DEEP, only.suppliers)
    assert (got.answer, got.retracted) == ("verified", None)
    assert "Nobody who answered could say whether it was retracted" in got.explanation


def test_a_doi_alone_shows_what_it_belongs_to() -> None:
    got = check_written("https://doi.org/10.1038/nature14539", world().suppliers)
    assert got.answer == "verified"
    assert '"Deep learning"' in got.explanation
    assert "Check that this is the source you mean" in got.explanation


def test_a_text_that_cannot_be_read_is_not_guessed_at() -> None:
    asked = world()
    got = check_written("the paper by that professor", asked.suppliers)
    assert got.answer == "could_not_check"
    assert check_written(f"{APA} " * 30, asked.suppliers).answer == "could_not_check"
    assert asked.asked == []


def test_a_source_from_the_library_is_checked_the_same_way() -> None:
    mine = Details(
        title="Deep learning",
        authors=[Author(family=f) for f in ("LeCun", "Bengio", "Hinton")],
        year=2015,
        venue="Nature",
    )
    assert check_details(mine, world().suppliers).answer == "verified"
    got = check_details(mine.model_copy(update={"year": 2016}), world().suppliers)
    assert [d.fact for d in got.differences] == ["year"]


def test_only_the_title_first_author_and_year_are_sent() -> None:
    asked = world()
    check_written(f"{VANCOUVER.partition(' doi')[0]} My notes: ask Amina.", asked.suppliers)
    assert asked.asked
    assert not any("Amina" in url or "notes" in url for url, _ in asked.asked)


@pytest.mark.parametrize(
    ("text", "families", "title", "year"),
    [  # The first three are samples of the National Library of Medicine.
        (
            "Halpern SD, Ubel PA, Caplan AL. Solid-organ transplantation in HIV-infected patients. "
            "N Engl J Med. 2002 Jul 25;347(4):284-7.",
            ["Halpern", "Ubel", "Caplan"],
            "Solid-organ transplantation in HIV-infected patients",
            2002,
        ),
        (
            "Diabetes Prevention Program Research Group. Hypertension, insulin, and proinsulin in "
            "participants with impaired glucose tolerance. Hypertension. 2002;40(5):679-86.",
            ["Diabetes Prevention Program Research Group"],
            "Hypertension, insulin, and proinsulin in participants with impaired glucose tolerance",
            2002,
        ),
        (
            "Gilstrap LC 3rd, Cunningham FG, VanDorsten JP, editors. Operative obstetrics. 2nd ed. "
            "New York: McGraw-Hill; 2002.",
            ["Gilstrap", "Cunningham", "VanDorsten"],
            "Operative obstetrics",
            2002,
        ),
        (
            "World Health Organization. (2022, March 21). Drinking water. https://www.who.int/x",
            ["World Health Organization"],
            "Drinking water",
            2022,
        ),
    ],
)
def test_written_references_are_taken_apart(
    text: str, families: list[str], title: str, year: int
) -> None:
    claim = read(text)
    assert claim is not None
    assert [a.family for a in claim.authors] == families
    assert (claim.title, claim.year) == (title, year)
