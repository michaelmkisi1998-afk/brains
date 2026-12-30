import os

import pytest
from pydantic import SecretStr

from core.problems import Problem
from modules.references import web
from modules.references.names import close, marked, same_journal, split
from modules.references.replies_for_tests import (
    CROSSREF,
    DEEP,
    DEEP_CROSSREF,
    DEEP_OPENALEX,
    DEEP_SCHOLAR,
    ILEAL,
    ILEAL_CROSSREF,
    ILEAL_OPENALEX,
    OPENALEX,
    SCHOLAR,
    World,
    crossref,
    openalex,
)
from modules.references.schemas import doi_in
from modules.references.search import look_up, search
from modules.references.suppliers import search_words
from modules.references.web import NoAnswer, Reply, ScholarSettings


def no_wait(seconds: float) -> None: ...


@pytest.fixture(autouse=True)
def plain(monkeypatch: pytest.MonkeyPatch) -> None:
    """No waiting, and no key from this PC."""
    monkeypatch.setattr(web.time, "sleep", no_wait)
    monkeypatch.setattr(web, "GAPS", dict.fromkeys(web.GAPS, 0.0))
    empty = ScholarSettings(
        openalex_key=SecretStr(""),
        semantic_scholar_key=SecretStr(""),
        crossref_contact=SecretStr(""),
    )
    monkeypatch.setattr(web, "settings", lambda: empty)


def deep(**wrong: Reply | Exception) -> World:
    hosts = {"openalex": OPENALEX, "crossref": CROSSREF, "scholar": SCHOLAR}
    return World(
        [DEEP_OPENALEX],
        [DEEP_CROSSREF],
        [DEEP_SCHOLAR],
        {hosts[name]: reply for name, reply in wrong.items()},
    )


def test_one_work_from_three_suppliers_with_the_source_of_each_fact() -> None:
    found = search("deep learning", suppliers=deep().suppliers)
    assert found.missing == []
    assert len(found.works) == 1
    work = found.works[0]
    assert (work.title, work.year, work.venue, work.doi) == ("Deep learning", 2015, "Nature", DEEP)
    assert (work.volume, work.issue, work.pages) == ("521", "7553", "436-444")
    assert [(a.family, a.given) for a in work.authors] == [
        ("LeCun", "Yann"),
        ("Bengio", "Yoshua"),
        ("Hinton", "Geoffrey"),
    ]
    assert work.type == "article"
    assert work.retracted is False
    assert work.countries == ["TZ"]
    assert work.open_copy == "https://hal.science/hal-04206682v1/file/Lecun2015.pdf"
    assert set(work.records) == {"openalex", "crossref", "semantic_scholar"}
    assert work.sources["authors"] == "crossref"
    assert work.sources["open_copy"] == work.sources["countries"] == "openalex"


def test_only_the_open_abstract_is_taken() -> None:
    work = look_up(DEEP, deep().suppliers).works[0]
    assert (work.abstract, work.sources["abstract"]) == ("Deep learning works. Deep", "openalex")
    without = look_up(DEEP, deep(openalex=Reply(500)).suppliers).works[0]
    assert without.abstract is None


@pytest.mark.parametrize(
    ("wrong", "reason"),
    [
        (Reply(503), "down"),
        (NoAnswer("slow"), "slow"),
        (Reply(429, headers={"retry-after": "38"}), "busy"),
        (Reply(403), "refused"),
        (Reply(200, b"<html>Sign in to this network</html>"), "unreadable"),
        (Reply(200, b'{"unexpected": true}'), "unreadable"),
    ],
)
@pytest.mark.parametrize("who", ["openalex", "crossref"])
def test_if_one_fails_the_others_answer_and_the_reply_says_who(
    who: str, wrong: Reply | Exception, reason: str
) -> None:
    found = search("deep learning", suppliers=deep(**{who: wrong}).suppliers)
    assert [w.doi for w in found.works] == [DEEP]
    assert [(m.supplier, m.reason) for m in found.missing] == [(who, reason)]


def test_if_all_fail_nothing_is_found_and_all_are_named() -> None:
    down = Reply(500)
    found = search(
        "deep learning", suppliers=deep(openalex=down, crossref=down, scholar=down).suppliers
    )
    assert found.works == []
    assert {m.supplier for m in found.missing} == {"openalex", "crossref", "semantic_scholar"}


def test_one_odd_record_does_not_hide_the_others() -> None:
    odd = {"DOI": "10.5555/odd", "title": ["Deep learning, oddly"], "author": "nobody"}
    empty: dict[str, object] = {"DOI": "10.5555/empty", "title": []}
    found = search("deep learning", suppliers=World(crossref=[odd, empty, DEEP_CROSSREF]).suppliers)
    assert [w.doi for w in found.works] == [DEEP]


def test_a_retraction_is_told_even_if_only_one_supplier_knows() -> None:
    unaware = ILEAL_OPENALEX | {
        "is_retracted": False,
        "is_pulled": False,
        "title": "Ileal-lymphoid",
    }
    work = look_up(ILEAL, World([unaware], [ILEAL_CROSSREF]).suppliers).works[0]
    assert work.retracted is True
    assert work.sources["retracted"] == "crossref"
    assert work.title.startswith("Ileal-lymphoid-nodular")  # Not "RETRACTED: ".
    corrected = ILEAL_CROSSREF | {"updated-by": [{"type": "correction"}], "title": ["Ileal"]}
    assert look_up(ILEAL, World(crossref=[corrected]).suppliers).works[0].retracted is False


def test_retracted_works_are_asked_for_because_openalex_hides_them() -> None:
    world = deep()
    search("deep learning", suppliers=world.suppliers)
    assert all("include_pulled=true" in url for url, _ in world.asked if OPENALEX in url)


def test_the_same_work_without_a_doi_is_joined_by_title_year_and_first_author() -> None:
    title = "Water points and school attendance in Dodoma"
    known = crossref("10.5555/wells.1", title, 2019, [("Juma", "Mushi"), ("Hawa", "Ally")])
    copy = openalex(
        "W1", None, "Water Points and School Attendance in Dodoma.", 2020, ["Juma Mushi"]
    )
    found = search("water school dodoma", suppliers=World([copy], [known]).suppliers)
    assert len(found.works) == 1
    assert found.works[0].records == {"openalex": "W1", "crossref": "10.5555/wells.1"}


@pytest.mark.parametrize(
    ("title", "year", "name", "doi"),
    [
        ("Water points and school attendance in Dodoma", 2019, "Juma Mushi", "10.5555/other"),
        ("Water points and school attendance in Dodoma", 2015, "Juma Mushi", None),
        ("Water points and school attendance in Dodoma", 2019, "Neema Kessy", None),
        ("Water points and school attendance in Dodoma 2", 2019, "Juma Mushi", None),
    ],
)
def test_works_that_only_look_alike_stay_apart(
    title: str, year: int, name: str, doi: str | None
) -> None:
    first = crossref(
        "10.5555/wells.1", "Water points and school attendance in Dodoma", 2019, [("Juma", "Mushi")]
    )
    other = openalex("W1", doi, title, year, [name])
    assert (
        len(search("water school dodoma", suppliers=World([other], [first]).suppliers).works) == 2
    )


def test_only_search_words_leave_brains() -> None:
    world = deep()
    search(
        "deep learning AND amina@example.com https://my.example/draft (*)",
        suppliers=world.suppliers,
    )
    assert len(world.asked) == 3
    for url, headers in world.asked:
        assert "example" not in url
        assert "%40" not in url
        assert "deep+learning+and" in url.lower()
        assert set(headers) == {"Accept", "User-Agent"}
        assert headers["User-Agent"] == "reference-check/1.0"


def test_a_pasted_page_is_cut_to_a_few_words() -> None:
    assert len(search_words("maji safi " * 5000)) <= 200
    with pytest.raises(Problem) as refused:
        search(" !? ", suppliers=deep().suppliers)
    assert refused.value.status == 422


def test_keys_go_only_to_their_own_supplier_and_never_in_the_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mine = ScholarSettings(
        openalex_key=SecretStr("key-one"),
        semantic_scholar_key=SecretStr("key-two"),
        crossref_contact=SecretStr("brains@example.com"),
    )
    monkeypatch.setattr(web, "settings", lambda: mine)
    world = deep()
    look_up(DEEP, world.suppliers)
    sent = {url.split("/")[2]: headers for url, headers in world.asked}
    assert sent[OPENALEX]["Authorization"] == "Bearer key-one"
    assert sent[SCHOLAR]["x-api-key"] == "key-two"
    assert sent[CROSSREF]["User-Agent"] == "reference-check/1.0 (mailto:brains@example.com)"
    for host, headers in sent.items():
        said = " ".join(headers.values())
        assert ("key-one" in said) == (host == OPENALEX)
        assert ("key-two" in said) == (host == SCHOLAR)
    assert not any("key-" in url or "brains" in url for url, _ in world.asked)


@pytest.mark.parametrize(
    ("text", "doi"),
    [
        ("https://doi.org/10.1038/Nature14539.", "10.1038/nature14539"),
        ("(doi: 10.1016/S0140-6736(97)11096-0)", "10.1016/s0140-6736(97)11096-0"),
        ("https://doi.org/10.1016/S0140-6736%2897%2911096-0", "10.1016/s0140-6736(97)11096-0"),
        ("<https://doi.org/10.5555/abc>", "10.5555/abc"),
        ("10.1002/(SICI)1097-0258(19980815)17:15<1623::AID>3.0.CO;2-S",) * 2,
        ("Version 10.4 of 2015", ""),
    ],
)
def test_a_doi_is_found_whole(text: str, doi: str) -> None:
    assert doi_in(text) == doi.lower()


def test_names_and_titles() -> None:
    assert split("Heather A. Piwowar").family == "Piwowar"
    assert split("Maria van der Berg").family == "van der Berg"
    assert split("Martin Luther King Jr.").suffix == "Jr."
    assert split("Ministry of Water").organisation
    assert close("Rural water suply in Tanzania", "Rural water supply in Tanzania")
    assert not close("Treatment with zinc in children", "Treatment without zinc in children")
    assert not close("Water in towns: Part I", "Water in towns: Part II")
    assert same_journal("N Engl J Med", "The New England Journal of Medicine")
    assert same_journal("BMJ", "British Medical Journal")
    assert not same_journal("Journal of Water", "Journal of Waste")
    assert marked("RETRACTED ARTICLE: Something")
    assert not marked("Retracted papers: a review")


@pytest.mark.suppliers
@pytest.mark.skipif(
    not os.environ.get("BRAINS_ASK_SUPPLIERS"),
    reason="Asks the real suppliers. Set BRAINS_ASK_SUPPLIERS=1 to run it",
)
def test_the_real_suppliers_still_answer_as_these_tests_think() -> None:
    found = look_up(DEEP)
    assert found.works, found.missing
    assert found.works[0].title == "Deep learning"
    assert found.works[0].year == 2015
