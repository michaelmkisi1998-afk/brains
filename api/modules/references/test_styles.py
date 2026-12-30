"""Expected lines are copied from guidance, never from the code. Each has its source beside it, read
on 29 December 2026:

NLM     Samples of Formatted References, https://www.nlm.nih.gov/bsd/uniform_requirements.html
ICMJE   Recommendations, section on references, https://www.icmje.org/recommendations/
PURDUE  Purdue OWL, APA 7: Author/Authors, Books, Other Print Sources, Electronic Sources, and
        In-Text Citations, https://owl.purdue.edu/owl/research_and_citation/apa_style/
RULE    Worked out by hand from a rule in one of these, because there is no example of it.

The APA's own site does not let programs read it, so Purdue's guide to the 7th edition stands in.
Page ranges have the longer dash that the APA asks for, which Purdue's pages do not show."""

import time
from datetime import date
from typing import Any

import pytest

from modules.documents.schemas import Run
from modules.references.schemas import Author, Details, Kind
from modules.references.styles import Book, Cited, Style


def people(names: str) -> list[Author]:
    """Mushi, Juma; Ally, H. An equals sign stands before an organisation."""
    out: list[Author] = []
    for name in filter(None, names.split("; ")):
        if name.startswith("="):
            out.append(Author(family=name[1:], organisation=True))
        else:
            family, given, suffix = [*name.split(", "), "", ""][:3]
            out.append(Author(family=family, given=given, suffix=suffix))
    return out


def source(kind: Kind, who: str, year: int | None, title: str, **more: Any) -> Details:
    if "editors" in more:
        more["editors"] = people(more["editors"])
    return Details(type=kind, title=title, authors=people(who), year=year, **more)


def shown(runs: list[Run]) -> str:
    """Italics between stars."""
    return "".join(f"*{r.text}*" if r.italic else r.text for r in runs)


def one(style: Style, details: Details) -> str:
    return shown(Book(style, {"a": details}, ["a"]).listed()[0].runs)


APA: list[tuple[Details, str]] = [
    (  # PURDUE, single author, and a book
        source(
            "book",
            "Ahmed, Sara",
            2012,
            "On being included: Racism and diversity in institutional life",
            publisher="Duke University Press",
            place="Durham",
        ),
        "Ahmed, S. (2012). *On being included: Racism and diversity in institutional life*. "
        "Duke University Press.",
    ),
    (  # PURDUE, two authors, with the DOI as the 7th edition writes it
        source(
            "article",
            "Soto, C. J.; John, O. P.",
            2017,
            "The next big five inventory (BFI-2): Developing and assessing a hierarchical model "
            "with 15 facets to enhance bandwidth, fidelity, and predictive power",
            venue="Journal of Personality and Social Psychology",
            volume="113",
            issue="1",
            pages="117-143",
            doi="10.1037/pspp0000096",
        ),
        "Soto, C. J., & John, O. P. (2017). The next big five inventory (BFI-2): Developing and "
        "assessing a hierarchical model with 15 facets to enhance bandwidth, fidelity, and "
        "predictive power. *Journal of Personality and Social Psychology*, *113*(1), 117\u2013143. "
        "https://doi.org/10.1037/pspp0000096",
    ),
    (  # PURDUE, three to twenty authors
        source(
            "article",
            "Nguyen, T.; Carnevale, J. J.; Scholer, A. A.; Miele, D. B.; Fujita, K.",
            2019,
            "Metamotivational knowledge of the role of high-level and low-level construal in "
            "goal-relevant task performance",
            venue="Journal of Personality and Social Psychology",
            volume="117",
            issue="5",
            pages="879-899",
            doi="10.1037/pspa0000166",
        ),
        "Nguyen, T., Carnevale, J. J., Scholer, A. A., Miele, D. B., & Fujita, K. (2019). "
        "Metamotivational knowledge of the role of high-level and low-level construal in "
        "goal-relevant task performance. *Journal of Personality and Social Psychology*, *117*(5), "
        "879\u2013899. https://doi.org/10.1037/pspa0000166",
    ),
    (  # PURDUE, edited book
        source(
            "book",
            "",
            2019,
            "A new companion to Malory",
            editors="Leitch, M. G.; Rushton, C. J.",
            publisher="D. S. Brewer",
        ),
        "Leitch, M. G., & Rushton, C. J. (Eds.). (2019). *A new companion to Malory*. D. S. "
        "Brewer.",
    ),
    (  # PURDUE, another edition than the first
        source(
            "book",
            "Belcher, W.",
            2019,
            "Writing your journal article in twelve weeks: A guide to academic publishing success",
            edition=2,
            publisher="University of Chicago Press",
        ),
        "Belcher, W. (2019). *Writing your journal article in twelve weeks: A guide to academic "
        "publishing success* (2nd ed.). University of Chicago Press.",
    ),
    (  # PURDUE, chapter in an edited book
        source(
            "chapter",
            "Armstrong, D.",
            2019,
            "Malory and character",
            editors="Leitch, M. G.; Rushton, C. J.",
            venue="A new companion to Malory",
            pages="144-163",
            publisher="D. S. Brewer",
        ),
        "Armstrong, D. (2019). Malory and character. In M. G. Leitch & C. J. Rushton (Eds.), *A "
        "new companion to Malory* (pp. 144\u2013163). D. S. Brewer.",
    ),
    (  # PURDUE, unknown author
        source(
            "book",
            "",
            2003,
            "Merriam-Webster's collegiate dictionary",
            edition=11,
            publisher="Merriam-Webster",
        ),
        "*Merriam-Webster's collegiate dictionary* (11th ed.). (2003). Merriam-Webster.",
    ),
    (  # PURDUE, published dissertation
        source(
            "thesis",
            "Angeli, E. L.",
            2012,
            "Networks of communication in emergency medical services",
            number="Publication No. 3544643",
            label="Doctoral dissertation",
            publisher="Purdue University",
            venue="ProQuest Dissertations Publishing",
        ),
        "Angeli, E. L. (2012). *Networks of communication in emergency medical services* "
        "(Publication No. 3544643) [Doctoral dissertation, Purdue University]. ProQuest "
        "Dissertations Publishing.",
    ),
    (  # PURDUE, unpublished dissertation
        source(
            "thesis",
            "Samson, J. M.",
            2016,
            "Human trafficking and globalization",
            label="Doctoral dissertation",
            publisher="Virginia Polytechnic Institute and State University",
        ),
        "Samson, J. M. (2016). *Human trafficking and globalization* [Unpublished doctoral "
        "dissertation]. Virginia Polytechnic Institute and State University.",
    ),
    (  # PURDUE, report by an organisation, which is also its publisher
        source(
            "report",
            "=United States Government Accountability Office",
            2019,
            "Performance and accountability report: Fiscal year 2019",
            publisher="United States Government Accountability Office",
            url="https://www.gao.gov/assets/710/702715.pdf",
        ),
        "United States Government Accountability Office. (2019). *Performance and accountability "
        "report: Fiscal year 2019*. https://www.gao.gov/assets/710/702715.pdf",
    ),
    (  # PURDUE, report by individual authors
        source(
            "report",
            "Palanker, D.; Volk, J.; Lucia, K.; Thomas, K.",
            2018,
            "Mental health parity at risk: Deregulating the individual market and the impact on "
            "mental health coverage",
            publisher="National Alliance on Mental Illness",
            url="https://www.nami.org/ParityatRisk.pdf",
        ),
        "Palanker, D., Volk, J., Lucia, K., & Thomas, K. (2018). *Mental health parity at risk: "
        "Deregulating the individual market and the impact on mental health coverage*. National "
        "Alliance on Mental Illness. https://www.nami.org/ParityatRisk.pdf",
    ),
    (  # PURDUE, webpage by a person
        source(
            "web",
            "Price, D.",
            2018,
            "Laziness does not exist",
            month=3,
            day=23,
            venue="Medium",
            url="https://humanparts.medium.com/laziness-does-not-exist-3af27e312d01",
            accessed=date(2026, 6, 1),
        ),
        "Price, D. (2018, March 23). *Laziness does not exist*. Medium. "
        "https://humanparts.medium.com/laziness-does-not-exist-3af27e312d01",
    ),
    (  # PURDUE, webpage without a date
        source(
            "web",
            "=National Alliance on Mental Illness",
            None,
            "Mental health conditions",
            venue="National Alliance on Mental Illness",
            url="https://www.nami.org/Learn-More/Mental-Health-Conditions",
        ),
        "National Alliance on Mental Illness. (n.d.). *Mental health conditions*. "
        "https://www.nami.org/Learn-More/Mental-Health-Conditions",
    ),
    (  # RULE: PURDUE gives the day of reading for pages that change, "Retrieved Month Date, Year,
        # from URL". BRAINS does so when the page has no date of its own.
        source(
            "web",
            "=Ministry of Water",
            None,
            "Water points",
            url="https://maji.example/points",
            accessed=date(2026, 6, 1),
        ),
        "Ministry of Water. (n.d.). *Water points*. Retrieved June 1, 2026, from "
        "https://maji.example/points",
    ),
    (  # RULE: the manual's form for a talk: who (year, days). Title [kind]. Conference, place.
        source(
            "conference",
            "Mushi, J.; Ally, H.",
            2019,
            "Water in schools",
            month=8,
            day=8,
            last_day=11,
            label="Paper presentation",
            event="Third Water Conference",
            event_place="Dodoma, Tanzania",
        ),
        "Mushi, J., & Ally, H. (2019, August 8\u201311). *Water in schools* [Paper presentation]. "
        "Third Water Conference, Dodoma, Tanzania.",
    ),
    (  # RULE: PURDUE says that a paper in proceedings follows a chapter in an edited book
        source(
            "conference",
            "Mushi, J.",
            2019,
            "Water in schools",
            editors="Kessy, P.",
            venue="Proceedings of the Third Water Conference",
            pages="12-19",
            publisher="Water Press",
            doi="10.5555/talk.1",
        ),
        "Mushi, J. (2019). Water in schools. In P. Kessy (Ed.), *Proceedings of the Third Water "
        "Conference* (pp. 12\u201319). Water Press. https://doi.org/10.5555/talk.1",
    ),
    (  # RULE: a suffix follows the initials, a question mark ends a title, and an article with a
        # number instead of pages says so
        source(
            "article",
            "King, Martin L, Jr.; van der Berg, Anne-Marie",
            2020,
            "What now?",
            venue="Water",
            volume="7",
            article_number="e12",
        ),
        "King, M. L., Jr., & van der Berg, A.-M. (2020). What now? *Water*, *7*, Article e12.",
    ),
]


@pytest.mark.parametrize(("details", "line"), APA, ids=[f"{d.type} {d.title[:30]}" for d, _ in APA])
def test_apa_list(details: Details, line: str) -> None:
    assert one("apa", details) == line


PEGION = (
    "Pegion, K.; Kirtman, B. P.; Becker, E.; Collins, D. C.; LaJoie, E.; Burgman, R.; Bell, R.; "
    "DelSole, R.; Min, D.; Zhu, Y.; Li, W.; Sinsky, E.; Guan, H.; Gottschalck, J.; Metzger, E. J.; "
    "Barton, N. P.; Achuthavarier, D.; Marshak, J.; Koster, R."
)


def test_apa_with_more_than_twenty_authors() -> None:
    # PURDUE, more than twenty authors: the first nineteen, an ellipsis, and the last.
    many = source("book", f"{PEGION}; Middle, A.; Middle, B.; Kim, H.", 2019, "The experiment")
    assert one("apa", many) == (
        "Pegion, K., Kirtman, B. P., Becker, E., Collins, D. C., LaJoie, E., Burgman, R., Bell, "
        "R., DelSole, R., Min, D., Zhu, Y., Li, W., Sinsky, E., Guan, H., Gottschalck, J., "
        "Metzger, E. J., Barton, N. P., Achuthavarier, D., Marshak, J., Koster, R., . . . "
        "Kim, H. (2019). *The experiment*."
    )
    # RULE: twenty are all named.
    twenty = source("book", f"{PEGION}; Kim, H.", 2019, "The experiment")
    assert "Koster, R., & Kim, H. (2019)" in one("apa", twenty)


VANCOUVER: list[tuple[Details, str]] = [
    (  # NLM 1, standard article, with its short journal name
        source(
            "article",
            "Halpern, SD; Ubel, PA; Caplan, AL",
            2002,
            "Solid-organ transplantation in HIV-infected patients",
            venue="New England Journal of Medicine",
            venue_short="N Engl J Med",
            volume="347",
            issue="4",
            pages="284-287",
        ),
        "Halpern SD, Ubel PA, Caplan AL. Solid-organ transplantation in HIV-infected patients. "
        "N Engl J Med. 2002;347(4):284-7.",
    ),
    (  # NLM 1, more than six authors
        source(
            "article",
            "Rose, ME; Huerbin, MB; Melick, J; Marion, DW; Palmer, AM; Schiding, JK; Kochanek, PM; "
            "Graham, SH",
            2002,
            "Regulation of interstitial excitatory amino acid concentrations after cortical "
            "contusion injury",
            venue="Brain Res",
            volume="935",
            issue="1-2",
            pages="40-46",
        ),
        "Rose ME, Huerbin MB, Melick J, Marion DW, Palmer AM, Schiding JK, et al. Regulation of "
        "interstitial excitatory amino acid concentrations after cortical contusion injury. Brain "
        "Res. 2002;935(1-2):40-6.",
    ),
    (  # NLM 2, organisation as author
        source(
            "article",
            "=Diabetes Prevention Program Research Group",
            2002,
            "Hypertension, insulin, and proinsulin in participants with impaired glucose tolerance",
            venue="Hypertension",
            volume="40",
            issue="5",
            pages="679-86",
        ),
        "Diabetes Prevention Program Research Group. Hypertension, insulin, and proinsulin in "
        "participants with impaired glucose tolerance. Hypertension. 2002;40(5):679-86.",
    ),
    (  # NLM 3, people and an organisation
        source(
            "article",
            "Vallancien, G; Emberton, M; Harving, N; van Moorselaar, RJ; =Alf-One Study Group",
            2003,
            "Sexual dysfunction in 1,274 European men suffering from lower urinary tract symptoms",
            venue="J Urol",
            volume="169",
            issue="6",
            pages="2257-2261",
        ),
        "Vallancien G, Emberton M, Harving N, van Moorselaar RJ; Alf-One Study Group. Sexual "
        "dysfunction in 1,274 European men suffering from lower urinary tract symptoms. J Urol. "
        "2003;169(6):2257-61.",
    ),
    (  # NLM 4, no author
        source(
            "article",
            "",
            2002,
            "21st century heart solution may have a sting in the tail",
            venue="BMJ",
            volume="325",
            issue="7357",
            pages="184",
        ),
        "21st century heart solution may have a sting in the tail. BMJ. 2002;325(7357):184.",
    ),
    (  # NLM 10, issue with no volume
        source(
            "article",
            "Banit, DM; Kaufer, H; Hartford, JM",
            2002,
            "Intraoperative frozen section analysis in revision total joint arthroplasty",
            venue="Clin Orthop",
            issue="401",
            pages="230-238",
        ),
        "Banit DM, Kaufer H, Hartford JM. Intraoperative frozen section analysis in revision total "
        "joint arthroplasty. Clin Orthop. 2002;(401):230-8.",
    ),
    (  # NLM 36, article with a DOI and a number, without the PubMed numbers behind it
        source(
            "article",
            "Zhang, M; Holman, CD; Price, SD; Sanfilippo, FM; Preen, DB; Bulsara, MK",
            2009,
            "Comorbidity and repeat admission to hospital for adverse drug reactions in older "
            "adults: retrospective cohort study",
            venue="BMJ",
            volume="338",
            article_number="a2752",
            doi="10.1136/bmj.a2752",
        ),
        "Zhang M, Holman CD, Price SD, Sanfilippo FM, Preen DB, Bulsara MK. Comorbidity and repeat "
        "admission to hospital for adverse drug reactions in older adults: retrospective cohort "
        "study. BMJ. 2009;338:a2752. doi: 10.1136/bmj.a2752.",
    ),
    (  # NLM 19, book
        source(
            "book",
            "Murray, PR; Rosenthal, KS; Kobayashi, GS; Pfaller, MA",
            2002,
            "Medical microbiology",
            edition=4,
            place="St. Louis",
            publisher="Mosby",
        ),
        "Murray PR, Rosenthal KS, Kobayashi GS, Pfaller MA. Medical microbiology. 4th ed. St. "
        "Louis: Mosby; 2002.",
    ),
    (  # NLM 20, editors as authors
        source(
            "book",
            "",
            2002,
            "Operative obstetrics",
            editors="Gilstrap, LC, III; Cunningham, FG; VanDorsten, JP",
            edition=2,
            place="New York",
            publisher="McGraw-Hill",
        ),
        "Gilstrap LC 3rd, Cunningham FG, VanDorsten JP, editors. Operative obstetrics. 2nd ed. New "
        "York: McGraw-Hill; 2002.",
    ),
    (  # NLM 23, chapter
        source(
            "chapter",
            "Meltzer, PS; Kallioniemi, A; Trent, JM",
            2002,
            "Chromosome alterations in human solid tumors",
            editors="Vogelstein, B; Kinzler, KW",
            venue="The genetic basis of human cancer",
            place="New York",
            publisher="McGraw-Hill",
            pages="93-113",
        ),
        "Meltzer PS, Kallioniemi A, Trent JM. Chromosome alterations in human solid tumors. In: "
        "Vogelstein B, Kinzler KW, editors. The genetic basis of human cancer. New York: "
        "McGraw-Hill; 2002. p. 93-113.",
    ),
    (  # NLM 25, conference paper
        source(
            "conference",
            "Christensen, S; Oppacher, F",
            2002,
            "An analysis of Koza's computational effort statistic for genetic programming",
            editors="Foster, JA; Lutton, E; Miller, J; Ryan, C; Tettamanzi, AG",
            venue="Genetic programming. EuroGP 2002: Proceedings of the 5th European Conference on "
            "Genetic Programming",
            month=4,
            day=3,
            last_day=5,
            event_place="Kinsdale, Ireland",
            place="Berlin",
            publisher="Springer",
            pages="182-191",
        ),
        "Christensen S, Oppacher F. An analysis of Koza's computational effort statistic for "
        "genetic programming. In: Foster JA, Lutton E, Miller J, Ryan C, Tettamanzi AG, editors. "
        "Genetic programming. EuroGP 2002: Proceedings of the 5th European Conference on Genetic "
        "Programming; 2002 Apr 3-5; Kinsdale, Ireland. Berlin: Springer; 2002. p. 182-91.",
    ),
    (  # NLM 26, report, without its contract number and its sponsor
        source(
            "report",
            "Russell, ML; Goth-Goldstein, R; Apte, MG; Fisk, WJ",
            2002,
            "Method for measuring the size distribution of airborne Rhinovirus",
            month=1,
            place="Berkeley (CA)",
            publisher="Lawrence Berkeley National Laboratory, Environmental Energy Technologies "
            "Division",
            number="Report No. LBNL49574",
        ),
        "Russell ML, Goth-Goldstein R, Apte MG, Fisk WJ. Method for measuring the size "
        "distribution of airborne Rhinovirus. Berkeley (CA): Lawrence Berkeley National "
        "Laboratory, Environmental Energy Technologies Division; 2002 Jan. Report No.: LBNL49574.",
    ),
    (  # NLM 27, dissertation
        source(
            "thesis",
            "Borkowski, MM",
            2002,
            "Infant sleep and feeding: a telephone survey of Hispanic Americans",
            label="Doctoral dissertation",
            place="Mount Pleasant (MI)",
            publisher="Central Michigan University",
        ),
        "Borkowski MM. Infant sleep and feeding: a telephone survey of Hispanic Americans "
        "[dissertation]. Mount Pleasant (MI): Central Michigan University; 2002.",
    ),
    (  # NLM 37, a book on the internet
        source(
            "book",
            "",
            2001,
            "Improving palliative care for cancer",
            editors="Foley, KM; Gelband, H",
            place="Washington",
            publisher="National Academy Press",
            accessed=date(2002, 7, 9),
            url="https://www.nap.edu/catalog/10149/improving-palliative-care-for-cancer",
        ),
        "Foley KM, Gelband H, editors. Improving palliative care for cancer [Internet]. "
        "Washington: National Academy Press; 2001 [cited 2002 Jul 9]. Available from: "
        "https://www.nap.edu/catalog/10149/improving-palliative-care-for-cancer",
    ),
    (  # RULE: NLM 38 for the form of a page, and Citing Medicine for a date that is not known
        source(
            "web",
            "=Ministry of Water",
            None,
            "Water points",
            venue="Maji",
            place="Dodoma",
            accessed=date(2026, 6, 1),
            url="https://maji.example/points",
        ),
        "Ministry of Water. Water points [Internet]. Dodoma: Maji; [date unknown] [cited 2026 Jun "
        "1]. Available from: https://maji.example/points",
    ),
]


@pytest.mark.parametrize(
    ("details", "line"), VANCOUVER, ids=[f"{d.type} {d.title[:30]}" for d, _ in VANCOUVER]
)
def test_vancouver_list(details: Details, line: str) -> None:
    assert one("vancouver", details) == line


def test_a_seventh_author_is_the_first_to_be_left_out() -> None:
    six = "Aa, A; Bb, B; Cc, C; Dd, D; Ee, E; Ff, F"
    assert one("vancouver", source("book", six, 2002, "T")).startswith(
        "Aa A, Bb B, Cc C, Dd D, Ee E, Ff F. T"
    )
    seven = source("book", f"{six}; Gg, G", 2002, "T")
    assert one("vancouver", seven).startswith("Aa A, Bb B, Cc C, Dd D, Ee E, Ff F, et al. T")


# In the text


def cite(style: Style, library: dict[str, Details], keys: str, narrative: bool = False) -> str:
    """Keys apart by spaces, each with a page behind a colon if there is one."""
    cited = [Cited(key=k.split(":")[0], locator=k.partition(":")[2]) for k in keys.split()]
    return shown(Book(style, library, list(library)).in_text(cited, narrative))


def article(who: str, year: int | None, title: str = "Water", **more: Any) -> Details:
    return source("article", who, year, title, **more)


def test_apa_in_the_text() -> None:
    library = {
        "ahmed": article("Ahmed, S.", 2016),
        "petty": article("Wegener, D.; Petty, R.", 1994),
        "kernis": article("Kernis, M.; Cornell, D.; Sun, C.", 1993),
        "apa": article("=American Psychological Association", 2000),
        "smith": article("Smith, J.", None),
    }
    # PURDUE, in-text citations: one, two, and three or more authors, and an organisation
    assert cite("apa", library, "ahmed") == "(Ahmed, 2016)"
    assert cite("apa", library, "ahmed", narrative=True) == "Ahmed (2016)"
    assert cite("apa", library, "petty") == "(Wegener & Petty, 1994)"
    assert cite("apa", library, "petty", narrative=True) == "Wegener and Petty (1994)"
    assert cite("apa", library, "kernis") == "(Kernis et al., 1993)"
    assert cite("apa", library, "kernis", narrative=True) == "Kernis et al. (1993)"
    assert (
        cite("apa", library, "apa", narrative=True) == "American Psychological Association (2000)"
    )
    assert cite("apa", library, "smith") == "(Smith, n.d.)"
    # PURDUE: several works stand in the order of the reference list, with ; between them
    assert cite("apa", library, "petty ahmed") == "(Ahmed, 2016; Wegener & Petty, 1994)"
    # RULE: PURDUE has "(as cited in Smith, 2003, p. 102)"
    assert cite("apa", library, "ahmed:p.102") == "(Ahmed, 2016, p.102)"


def test_apa_same_author_and_year() -> None:
    # PURDUE, "Two or More Works by the Same Author in the Same Year": letters follow the titles.
    library = {
        "three": article("Berndt, T. J.", 2004, "Friendship and three A's"),
        "shifts": article("Berndt, T. J.", 2004, "Children's friendships: Shifts"),
        "none2": article("Berndt, T. J.", None, "The second"),
        "none1": article("Berndt, T. J.", None, "A first"),
        "other": article("Berndt, T. J.; Ally, H.", 2004, "An older idea"),
    }
    lines = [(e.key, shown(e.runs)[:40]) for e in Book("apa", library, list(library)).listed()]
    assert [key for key, _ in lines] == ["none1", "none2", "shifts", "three", "other"]
    assert lines[0][1].startswith("Berndt, T. J. (n.d.-a). A first")
    assert lines[2][1].startswith("Berndt, T. J. (2004a). Children's")
    assert lines[3][1].startswith("Berndt, T. J. (2004b). Friendship")
    assert "(2004)" in lines[4][1]
    assert cite("apa", library, "three") == "(Berndt, 2004b)"
    assert cite("apa", library, "three shifts none1") == "(Berndt, n.d.-a, 2004a, 2004b)"


def test_apa_a_year_alone_stands_before_a_full_date() -> None:
    # PURDUE: "Works with only a year should be listed before those with a more specific date. List
    # specific dates chronologically."
    library = {
        "may": source("web", "=WHO", 2020, "Aa", month=5, day=2),
        "march": source("web", "=WHO", 2020, "Bb", month=3, day=9),
        "year": source("web", "=WHO", 2020, "Cc"),
    }
    listed = Book("apa", library, list(library)).listed()
    assert [e.key for e in listed] == ["year", "march", "may"]
    assert shown(listed[1].runs) == "WHO. (2020b, March 9). *Bb*."


def test_apa_names_that_would_be_confused() -> None:
    # PURDUE, three or more authors: enough names to tell the two apart
    jones = {
        "one": article("Jones, A.; Smith, B.; Liu, C.; Huang, D.; Kim, E.", 2020),
        "two": article("Jones, A.; Smith, B.; Ruiz, C.; Wang, D.; Stanton, E.", 2020),
    }
    assert cite("apa", jones, "one") == "(Jones, Smith, Liu, et al., 2020)"
    assert cite("apa", jones, "two") == "(Jones, Smith, Ruiz, et al., 2020)"
    # PURDUE: "In the case that et al. would stand in for just one author, write the author's name"
    three = {
        "one": article("Jones, A.; Smith, B.; Liu, C.", 2020),
        "two": article("Jones, A.; Smith, B.; Ruiz, C.", 2020),
    }
    assert cite("apa", three, "one") == "(Jones, Smith, & Liu, 2020)"
    # PURDUE, authors with the same last name
    same = {
        "e": article("Johnson, E.", 2001),
        "l": article("Johnson, L.", 1998),
    }
    assert cite("apa", same, "l e") == "(E. Johnson, 2001; L. Johnson, 1998)"


def test_apa_without_an_author() -> None:
    # PURDUE, unknown author: quotation marks for an article, italics for a book
    library = {
        "using": article("", 2001, "Using citations"),
        "book": source("book", "", 2003, "Merriam-Webster's collegiate dictionary"),
    }
    assert cite("apa", library, "using") == "(\u201cUsing citations,\u201d 2001)"
    assert cite("apa", library, "using", narrative=True) == "\u201cUsing citations\u201d (2001)"
    assert cite("apa", library, "book") == "(*Merriam-Webster's collegiate dictionary*, 2003)"


def test_apa_order_of_the_list() -> None:
    # PURDUE: one author before the same one with others, then by the second author, then by year.
    # RULE: accents and spaces do not count, and a title without an author stands by its first word.
    library = {
        "south": article("Agnew, C. R.; South, S. C.", 2014),
        "kum": article("Arriaga, X. B.; Kumashiro, M.", 2014),
        "cap": article("Arriaga, X. B.; Capezza, N. M.", 2015),
        "agnew": article("Agnew, C. R.", 2014),
        "new": article("Urcuioli, P. J.", 2015),
        "old": article("Urcuioli, P. J.", 2011),
        "none": article("Urcuioli, P. J.", None),
        "accent": article("\u00c1lvarez, B.", 2011),
        "title": article("", 2011, "The bridge"),
    }
    order = [e.key for e in Book("apa", library, list(library)).listed()]
    assert order == ["agnew", "south", "accent", "cap", "kum", "title", "none", "old", "new"]


def test_vancouver_numbers_follow_the_text() -> None:
    # ICMJE: "numbered consecutively in the order in which they are first mentioned in the text", in
    # "Arabic numerals in parentheses".
    library = {k: article(f"{k.title()}a, A", 2000) for k in "zyxwv"}
    listed = Book("vancouver", library, ["z", "y", "z", "x", "w", "v"]).listed()
    assert [(e.number, e.key) for e in listed] == [(1, "z"), (2, "y"), (3, "x"), (4, "w"), (5, "v")]
    assert cite("vancouver", library, "z") == "(1)"
    assert cite("vancouver", library, "y z") == "(1,2)"
    # RULE: three or more in a row become a range.
    assert cite("vancouver", library, "v z x w") == "(1,3-5)"
    assert cite("vancouver", library, "z:p.4 y") == "(1 p.4,2)"


def test_only_what_the_text_cites_is_listed() -> None:
    library = {"a": article("Aa, A.", 2000), "b": article("Bb, B.", 2001)}
    assert [e.key for e in Book("apa", library, ["b"]).listed()] == ["b"]
    assert Book("vancouver", library, []).listed() == []


def test_runs_are_what_documents_use_and_carry_no_web_marks() -> None:
    details = article("Mushi, J.", 2019, "Water <b>now</b>", venue="Water & Life", volume="4")
    runs = Book("apa", {"a": details}, ["a"]).listed()[0].runs
    assert all(isinstance(r, Run) for r in runs)
    assert [r.text for r in runs if r.italic] == ["Water & Life", "4"]


def test_a_long_document_is_quick() -> None:
    """300 sources and 300 citations, as in a whole dissertation. It took minutes once."""
    names = ["Mushi, J", "Mushi, A", "Ally, H", "Komba, A", "Said, B"]
    library = {
        str(n): article("; ".join(names[n % 5 :] + names[: n % 5]), 2000 + n % 3, f"Water {n}")
        for n in range(300)
    }
    began = time.monotonic()
    book = Book("apa", library, list(library))
    lines = [book.in_text([Cited(key=key)]) for key in library]
    assert len({shown(line) for line in lines}) == 300, "Each has a name of its own"
    assert time.monotonic() - began < 2
