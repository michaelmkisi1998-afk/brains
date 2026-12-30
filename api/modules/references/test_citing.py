from uuid import UUID

from core.database import new_id
from modules.documents.schemas import Cite, CitedSource, Contents, Paragraph, Run, SavedBlock
from modules.documents.service import reword
from modules.references.citing import styled
from modules.references.claims import find
from modules.references.places import places
from modules.references.schemas import Author, Details

MUSHI, ALLY = new_id(), new_id()
KNOWN = {
    MUSHI: Details(title="Wells", authors=[Author(family="Mushi", given="Juma")], year=2019),
    ALLY: Details(title="Rain", authors=[Author(family="Ally", given="Hawa")], year=2021),
}


def cite(id: str, *sources: UUID, locator: str = "") -> Cite:
    return Cite(id=id, sources=[CitedSource(reference_id=s, locator=locator) for s in sources])


def paragraph(*parts: str | tuple[str, Cite]) -> Paragraph:
    return Paragraph(
        runs=[Run(text=p) if isinstance(p, str) else Run(text=p[0], cite=p[1]) for p in parts]
    )


def words(block: SavedBlock) -> str:
    assert isinstance(block, Paragraph)
    return (f"{block.marker} " if block.marker else "") + "".join(r.text for r in block.runs)


def test_each_citation_stands_behind_its_own_sentence() -> None:
    text = paragraph(
        "Rain is rare. Most wells, e.g. in Dodoma, are dry ",
        ("(Mushi et al., 2019)", cite("a", MUSHI)),
        ". People walk 5 km.",
        ("[2]", cite("b", ALLY)),
        " ",
        ("Ally (2021)", cite("c", ALLY)),
        " counted 40 wells.",
    )
    assert [(p.cite.id, p.claim) for p in places([text])] == [
        ("a", "Most wells, e.g. in Dodoma, are dry."),
        ("b", "People walk 5 km."),
        ("c", "counted 40 wells."),
    ]


def test_the_list_and_the_text_follow_the_style() -> None:
    text = paragraph(
        "Dry ", ("x", cite("a", ALLY)), " and wet ", ("y", cite("b", MUSHI, ALLY, locator="p. 4"))
    )
    sections = [("Chapter One", 1, "body", [text]), ("Appendix A", 1, "body", list[SavedBlock]())]
    apa = styled("apa", KNOWN, sections)  # pyright: ignore[reportArgumentType]
    assert words(apa.sections[0][3][0]) == (
        "Dry (Ally, 2021) and wet (Ally, 2021, p. 4; Mushi, 2019, p. 4)"
    )
    assert [s[0] for s in apa.sections] == ["Chapter One", "References", "Appendix A"]
    listed = [words(b) for b in apa.sections[1][3]]
    assert listed == ["Ally, H. (2021). Rain.", "Mushi, J. (2019). Wells."]

    numbered = styled("vancouver", KNOWN, sections)  # pyright: ignore[reportArgumentType]
    lines = [words(b) for b in numbered.sections[1][3]]
    assert [line[:7] for line in lines] == ["1. Ally", "2. Mush"], "In the order of the text"


def test_a_list_goes_where_the_researcher_put_it() -> None:
    text = paragraph("Dry ", ("x", cite("a", ALLY)))
    here = [("Sources", 1, "body", [Contents(of="references")]), ("One", 1, "body", [text])]
    out = styled("apa", KNOWN, here).sections  # pyright: ignore[reportArgumentType]
    assert [(s[0], len(s[3])) for s in out] == [("Sources", 1), ("One", 1)]
    typed = [("One", 1, "body", [text]), ("REFERENCES", 1, "body", [paragraph("By hand.")])]
    out = styled("apa", KNOWN, typed).sections  # pyright: ignore[reportArgumentType]
    assert [words(b) for b in out[1][3]] == ["By hand.", "Ally, H. (2021). Rain."]


def test_a_text_without_library_citations_stays_as_it_is() -> None:
    sections = [("One", 1, "body", [paragraph("Dry (Mushi, 2019).")])]
    assert styled("apa", KNOWN, sections).sections == sections  # pyright: ignore[reportArgumentType]


def test_new_words_keep_a_citation_only_if_it_is_whole() -> None:
    old = paragraph("Wells are dry ", ("(Mushi, 2019)", cite("a", MUSHI)), ".")
    kept = reword(old, "Most wells are dry (Mushi, 2019).")
    assert [(r.text, bool(r.cite)) for r in kept.runs] == [
        ("Most wells are dry ", False),
        ("(Mushi, 2019)", True),
        (".", False),
    ]
    gone = reword(old, "Wells are dry (or so they say in 2019).")
    assert not any(r.cite for r in gone.runs)


def test_a_quotation_is_found_on_its_page_or_not_at_all() -> None:
    pages = [
        (1, "Water is life."),
        (2, "Forty of the 100 wells\nwere dry in \u2018June\u2019."),
        (3, "End"),
    ]
    assert find(pages, "forty of the 100 wells were dry in 'June'") == (2,)
    assert find([(None, pages[1][1])], "of the 100 wells were dry") == (None,)
    assert find(pages, "Forty of the 200 wells were dry") is None
    assert find(pages, "wells were dry") is None, "Three words prove nothing"
    assert find(pages, "") is None
