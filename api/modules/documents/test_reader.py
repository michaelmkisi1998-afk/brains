import re
import zipfile
from collections import Counter
from collections.abc import Mapping
from io import BytesIO
from pathlib import Path
from typing import Protocol

import pytest
from docx import Document
from docx.shared import Cm
from PIL import Image

from modules.documents.reader import read_docx
from modules.documents.schemas import (
    Block,
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Table,
)
from sandbox import draft
from sandbox.draft import CannotRead

PRACTICE = Path(__file__).parents[2] / "practice"
"""Invented studies, saved by Word itself. Nothing in them is real."""
NAMES = " ".join(
    f'xmlns:{short}="{name}"'
    for short, name in {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
        "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
        "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
        "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
        "v": "urn:schemas-microsoft-com:vml",
        "o": "urn:schemas-microsoft-com:office:office",
    }.items()
)
LINK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
HEADING = '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>Title</w:t></w:r></w:p>'
STYLES = (
    '<w:style w:type="paragraph" w:styleId="H1"><w:name w:val="heading 1"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="H2"><w:name w:val="heading 2"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/></w:style>'
)


def png(width: int = 20, height: int = 10, color: str = "red") -> bytes:
    out = BytesIO()
    Image.new("RGB", (width, height), color).save(out, "PNG")
    return out.getvalue()


def make(
    body: str,
    parts: Mapping[str, bytes | str] | None = None,
    links: Mapping[str, str] | None = None,
) -> bytes:
    """A Word file written by hand, so that a test can hold anything that Word can write."""
    root = f'<Relationships xmlns="{LINK.replace("officeDocument", "package")}">'
    targets = {"styles": "styles.xml", "numbering": "numbering.xml"} | dict(links or {})
    all_parts: dict[str, bytes | str] = {
        "_rels/.rels": f'{root}<Relationship Id="r" Type="{LINK}/officeDocument" '
        'Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": root
        + "".join(
            f'<Relationship Id="{n}" Type="{LINK}/{n.rstrip("0123456789")}" Target="{t}"/>'
            for n, t in targets.items()
        )
        + "</Relationships>",
        "word/document.xml": f"<w:document {NAMES}><w:body>{body}</w:body></w:document>",
        "word/styles.xml": f"<w:styles {NAMES}>{STYLES}</w:styles>",
        **(parts or {}),
    }
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in all_parts.items():
            archive.writestr(name, content)
    return out.getvalue()


class Read(Protocol):
    def __call__(
        self,
        body: str,
        parts: Mapping[str, bytes | str] | None = None,
        links: Mapping[str, str] | None = None,
    ) -> DocumentContent: ...


@pytest.fixture
def read(tmp_path: Path) -> Read:
    def read(
        body: str,
        parts: Mapping[str, bytes | str] | None = None,
        links: Mapping[str, str] | None = None,
    ) -> DocumentContent:
        path = tmp_path / "in.docx"
        path.write_bytes(make(body, parts, links))
        return read_docx(path)

    return read


def text_of(block: Block) -> str:
    if isinstance(block, Heading):
        return block.text
    if isinstance(block, Paragraph):
        return "".join(r.text for r in block.runs)
    return ""


def blocks(content: DocumentContent) -> list[Block]:
    return [b for s in content.sections for b in s.blocks]


def texts(content: DocumentContent) -> list[str]:
    return [text_of(b) for b in blocks(content)]


def save(doc: object, tmp_path: Path) -> Path:
    path = tmp_path / "in.docx"
    doc.save(str(path))  # type: ignore[attr-defined]
    return path


def p(inside: str, properties: str = "") -> str:
    return f"<w:p><w:pPr>{properties}</w:pPr>{inside}</w:p>"


def r(text: str, properties: str = "") -> str:
    return f'<w:r><w:rPr>{properties}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def picture(link: str = "image1", cx: int = 1_800_000) -> str:
    return (
        f'<w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="900000"/><a:graphic>'
        '<a:graphicData uri="picture"><pic:pic><pic:blipFill>'
        f'<a:blip r:embed="{link}"/></pic:blipFill></pic:pic></a:graphicData></a:graphic>'
        "</wp:inline></w:drawing></w:r>"
    )


# Text


def test_headings_lists_and_text(tmp_path: Path) -> None:
    doc = Document()
    doc.add_paragraph("My title")
    doc.add_heading("CHAPTER ONE", 1)
    doc.add_paragraph("Plain ").add_run("bold").bold = True
    doc.add_paragraph("First", style="List Number")
    doc.add_paragraph("Second", style="List Number")
    doc.add_paragraph("ii.  Typed item")
    found = read_docx(save(doc, tmp_path)).sections[0].blocks

    assert [b.kind for b in found] == ["paragraph", "heading", *["paragraph"] * 4]
    assert isinstance(found[0], Paragraph)
    assert found[0].layout == "centre"
    assert isinstance(found[2], Paragraph)
    assert [(r.text, r.bold) for r in found[2].runs] == [("Plain ", False), ("bold", True)]
    items = [b for b in found[3:] if isinstance(b, Paragraph)]
    assert [(b.marker, b.runs[0].text) for b in items] == [
        ("1.", "First"),
        ("2.", "Second"),
        ("ii.", "Typed item"),
    ]


def test_text_in_every_kind_of_wrapper_is_kept(read: Read) -> None:
    field = '<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
    content = read(
        p(
            r("a ")
            + f'<w:hyperlink r:id="x">{r("link ")}</w:hyperlink>'
            + f'<w:ins w:id="1">{r("added ")}</w:ins>'
            + '<w:del w:id="2"><w:r><w:delText>gone </w:delText></w:r></w:del>'
            + f"<w:sdt><w:sdtContent>{r('control ')}</w:sdtContent></w:sdt>"
            + f'<w:fldSimple w:instr=" SEQ x ">{r("7 ")}</w:fldSimple>'
            + field.format("begin")
            + "<w:r><w:instrText> REF code </w:instrText></w:r>"
            + field.format("separate")
            + r("result ")
            + field.format("end")
            + f"<w:smartTag>{r('smart ')}</w:smartTag>"
            + f"<w:unknown><w:deeper>{r('new ')}</w:deeper></w:unknown>"
            + "<w:r><w:t>co</w:t><w:noBreakHyphen/><w:t>op</w:t><w:softHyphen/><w:tab/>"
            + "<w:t>end</w:t></w:r>"
        )
        + f"<w:sdt><w:sdtContent>{p(r('Wrapped'))}<w:tbl><w:tr><w:tc>{p(r('cell'))}</w:tc></w:tr>"
        + "</w:tbl></w:sdtContent></w:sdt>"
    )
    first, second, table = blocks(content)
    assert text_of(first) == ("a link added control 7 result smart new co\u2011op\u00ad\tend")
    assert text_of(second) == "Wrapped"
    assert isinstance(table, Table)
    assert table.rows[0][0].text == "cell"
    assert content.lost == {"tracked_change": 2}


def test_what_cannot_be_kept_is_counted(read: Read) -> None:
    box = "<w:txbxContent><w:p><w:r><w:t>boxed</w:t></w:r></w:p></w:txbxContent>"
    data = '<w:r><w:drawing><a:graphicData uri="http://x/{}"/></w:drawing></w:r>'
    both = (
        f"<w:r><mc:AlternateContent><mc:Choice><w:drawing>{box}</w:drawing></mc:Choice>"
        f"<mc:Fallback><w:pict><v:textbox>{box}</v:textbox></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )
    header = f"<w:hdr {NAMES}><w:p><w:r><w:t>Draft for Dr Mfano</w:t></w:r></w:p></w:hdr>"
    footer = (
        f"<w:ftr {NAMES}><w:p><w:r><w:t>Page </w:t></w:r><w:r><w:t>iv</w:t></w:r></w:p></w:ftr>"
    )
    content = read(
        p(
            r("Text")
            + both
            + data.format("chart")
            + data.format("diagram")
            + data.format("shape")
            + '<w:r><w:footnoteReference w:id="2"/><w:commentReference w:id="1"/></w:r>'
            + '<w:r><w:endnoteReference w:id="2"/></w:r><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath>'
            + '<w:r><w:object><v:shape><v:imagedata r:id="image1"/></v:shape>'
            + '<o:OLEObject ProgID="Excel.Sheet.12"/></w:object></w:r>'
            + picture("image1")
            + picture("nowhere")
        )
        + "<m:oMathPara><m:oMath/></m:oMathPara>"
        + '<w:sectPr><w:headerReference r:id="header1"/>'
        + '<w:footerReference r:id="footer1"/></w:sectPr>',
        {"word/a.emf": b"\x01\0\0\0", "word/h.xml": header, "word/f.xml": footer},
        {"image1": "a.emf", "header1": "h.xml", "footer1": "f.xml"},
    )
    assert content.lost == {
        "text_box": 1,
        "chart": 1,
        "drawing": 2,
        "footnote": 1,
        "endnote": 1,
        "comment": 1,
        "equation": 2,
        "embedded_file": 1,
        "picture": 2,
        "header_or_footer": 1,
    }
    assert texts(content) == ["Text"]


def test_moved_words_and_deleted_rows_appear_once(read: Read) -> None:
    row = f"<w:tr>{{}}<w:tc>{p(r('row'))}</w:tc></w:tr>"
    content = read(
        p(f"<w:moveFrom>{r('moved')}</w:moveFrom>{r('stays')}")
        + p(f"<w:moveTo>{r('moved')}</w:moveTo>")
        + f"<w:tbl>{row.format('')}{row.format('<w:trPr><w:del/></w:trPr>')}</w:tbl>"
    )
    assert texts(content)[:2] == ["stays", "moved"]
    table = blocks(content)[2]
    assert isinstance(table, Table)
    assert len(table.rows) == 1
    assert content.lost == {"tracked_change": 3}


def test_symbols_and_hidden_words(read: Read) -> None:
    content = read(
        p(
            r("p ")
            + '<w:r><w:sym w:font="Symbol" w:char="F0A3"/></w:r>'
            + r(" 0.05 ", "<w:vanish/>")
            + '<w:r><w:sym w:font="Wingdings" w:char="F0FE"/></w:r>'
            + '<w:r><w:sym w:font="Odd" w:char="E123"/></w:r>'
        )
    )
    assert texts(content) == ["p \u2264 0.05 \u2611\ufffd"]
    assert any("hidden" in w for w in content.warnings)
    assert any("special symbols" in w for w in content.warnings)


def test_bold_and_raised_come_from_styles_too(read: Read) -> None:
    styles = (
        '<w:style w:type="character" w:styleId="Strong"><w:name w:val="Strong"/>'
        "<w:rPr><w:b/></w:rPr></w:style>"
    )
    content = read(
        p(
            r("a", '<w:rStyle w:val="Strong"/>')
            + r("b", '<w:rStyle w:val="Strong"/><w:b w:val="0"/>')
            + r("2", '<w:vertAlign w:val="superscript"/>')
        ),
        {"word/styles.xml": f"<w:styles {NAMES}>{styles}</w:styles>"},
    )
    (only,) = blocks(content)
    assert isinstance(only, Paragraph)
    assert [(x.text, x.bold, x.raised) for x in only.runs] == [
        ("a", True, False),
        ("b", False, False),
        ("2", False, True),
    ]


# Headings


def test_typed_heading_is_found_and_reported(tmp_path: Path) -> None:
    doc = Document()
    doc.add_paragraph().add_run("2.3 Research Gap").bold = True
    doc.add_paragraph("2.3 litres were used each day.")
    content = read_docx(save(doc, tmp_path))

    assert content.sections[0].blocks[0] == Heading(level=2, text="2.3 Research Gap", unsure=True)
    assert content.sections[0].blocks[1].kind == "paragraph"
    assert content.warnings[0].startswith("1 heading was found by how the words look")


def test_a_custom_style_takes_its_level_from_the_heading_below_it(read: Read) -> None:
    styles = STYLES + (
        '<w:style w:type="paragraph" w:styleId="Mine"><w:name w:val="My title"/>'
        '<w:basedOn w:val="H2"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Loop"><w:name w:val="x"/>'
        '<w:basedOn w:val="Loop"/></w:style>'
    )
    content = read(
        p(r("Study area"), '<w:pStyle w:val="Mine"/>') + p(r("Words"), '<w:pStyle w:val="Loop"/>'),
        {"word/styles.xml": f"<w:styles {NAMES}>{styles}</w:styles>"},
    )
    assert blocks(content)[0] == Heading(level=2, text="Study area")
    assert blocks(content)[1].kind == "paragraph"


# Numbers


def numbering(levels: str, more: str = "") -> dict[str, str]:
    return {
        "word/numbering.xml": f'<w:numbering {NAMES}><w:abstractNum w:abstractNumId="0">{levels}'
        f'</w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>{more}'
        "</w:numbering>"
    }


def level(n: int, form: str, text: str) -> str:
    return (
        f'<w:lvl w:ilvl="{n}"><w:start w:val="1"/><w:numFmt w:val="{form}"/>'
        f'<w:lvlText w:val="{text}"/></w:lvl>'
    )


def item(text: str, at: int = 0, list_id: int = 1, style: str = "") -> str:
    named = f'<w:pStyle w:val="{style}"/>' if style else ""
    return p(
        r(text),
        f'{named}<w:numPr><w:ilvl w:val="{at}"/><w:numId w:val="{list_id}"/></w:numPr>',
    )


def test_numbers_that_word_shows_are_written_down(read: Read) -> None:
    levels = (
        level(0, "decimal", "%1") + level(1, "decimal", "%1.%2") + level(2, "lowerRoman", "%3)")
    )
    content = read(
        item("Introduction", 0, style="H1")
        + item("Background", 1, style="H2")
        + item("Problem", 1, style="H2")
        + item("one", 2)
        + item("two", 2)
        + item("Methods", 0, style="H1")
        + item("Design", 1, style="H2"),
        numbering(levels),
    )
    assert [
        (b.marker or "") + text_of(b) if b.kind == "paragraph" else text_of(b)
        for b in blocks(content)
    ] == [
        "1 Introduction",
        "1.1 Background",
        "1.2 Problem",
        "i)one",
        "ii)two",
        "2 Methods",
        "2.1 Design",
    ]


def test_a_second_list_starts_again_only_when_word_says_so(read: Read) -> None:
    again = (
        '<w:num w:numId="2"><w:abstractNumId w:val="0"/><w:lvlOverride w:ilvl="0">'
        '<w:startOverride w:val="1"/></w:lvlOverride></w:num>'
        '<w:num w:numId="3"><w:abstractNumId w:val="0"/></w:num>'
    )
    content = read(
        "".join(item("x", 0, n) for n in (1, 1, 2, 2, 3)),
        numbering(level(0, "lowerLetter", "(%1)"), again),
    )
    markers = [b.marker for b in blocks(content) if isinstance(b, Paragraph)]
    assert markers == ["(a)", "(b)", "(a)", "(b)", "(c)"]


def test_a_number_that_cannot_be_known_is_not_invented(read: Read) -> None:
    levels = level(0, "chicago", "%1") + level(1, "decimal", "%1.%2")
    content = read(item("odd") + item("deep", 1) + item("none", 0, 9), numbering(levels))
    found = [b for b in blocks(content) if isinstance(b, Paragraph)]
    assert [(b.marker, b.layout) for b in found] == [(None, "hanging")] * 3
    assert any("list numbers" in w for w in content.warnings)
    # Word has not shown any "1" yet, so nobody can say what stands before the dot.
    both = level(0, "decimal", "%1") + level(1, "decimal", "%1.%2")
    first, second = blocks(read(item("early", 1) + item("top"), numbering(both)))
    assert isinstance(first, Paragraph)
    assert isinstance(second, Paragraph)
    assert (first.marker, second.marker) == (None, "1")


# Tables


def test_joined_cells_and_caption(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("Results", 1)
    doc.add_paragraph("Table 3: Water use")
    t = doc.add_table(rows=3, cols=3)
    t.cell(0, 0).merge(t.cell(1, 0)).text = "Group"
    t.cell(0, 1).merge(t.cell(0, 2)).text = "Season"
    content = read_docx(save(doc, tmp_path))
    table = content.sections[0].blocks[1]

    assert isinstance(table, Table)
    assert table.caption == "Water use"
    assert (table.columns, table.header_rows) == (3, 2)
    assert (table.rows[0][0].down, table.rows[0][1].across) == (2, 2)
    assert [len(row) for row in table.rows] == [2, 2, 3]
    assert any("numbered again" in w for w in content.warnings)


def test_a_caption_with_no_table_stays_in_the_text(read: Read) -> None:
    content = read(p(r("Table 1: Lost")) + p(r("Table 2 shows water use")) + p(r("End")))
    assert texts(content) == ["Table 1: Lost", "Table 2 shows water use", "End"]


def test_uneven_rows_and_a_table_inside_a_table(read: Read) -> None:
    def tc(inside: str, settings: str = "") -> str:
        return f"<w:tc><w:tcPr>{settings}</w:tcPr>{inside}</w:tc>"

    inner = f"<w:tbl><w:tr>{tc(p(r('in1')))}{tc(p(r('in2')))}</w:tr></w:tbl>"
    content = read(
        "<w:tbl>"
        f"<w:tr>{tc(p(r('a')))}{tc(p(r('b')))}{tc(p(r('c')))}</w:tr>"
        f'<w:tr><w:trPr><w:gridBefore w:val="1"/></w:trPr>{tc(p(r("d")) + inner)}</w:tr>'
        f"<w:tr>{tc(p(r('e')), chr(60) + 'w:vMerge/' + chr(62))}</w:tr>"
        "</w:tbl>"
    )
    (table,) = blocks(content)
    assert isinstance(table, Table)
    assert [[c.text for c in row] for row in table.rows] == [
        ["a", "b", "c"],
        ["", "d\nin1\tin2"],
        ["e"],
    ]
    assert any("inside another table" in w for w in content.warnings)


# Pictures


def test_figure_and_contents(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("LIST OF FIGURES", 1)
    doc.add_paragraph().add_run().add_picture(BytesIO(png()), width=Cm(5))
    doc.add_paragraph("Figure 1: A small picture")
    found = read_docx(save(doc, tmp_path)).sections[0].blocks

    assert found[1] == Contents(of="figures")
    assert isinstance(found[2], Figure)
    with Image.open(BytesIO(found[2].image)) as image:
        assert (image.size, image.getpixel((0, 0))) == ((20, 10), (255, 0, 0))
    assert found[2].caption == "A small picture"
    assert round(found[2].width_cm, 2) == 5


def test_every_picture_in_a_paragraph_survives_with_its_text(read: Read) -> None:
    content = read(
        p(picture() + r("Between") + picture("image2", 3_600_000)),
        {"word/1.png": png(), "word/2.png": png(30, 30, "blue")},
        {"image1": "1.png", "image2": "2.png"},
    )
    found = blocks(content)
    assert [b.kind for b in found] == ["figure", "paragraph", "figure"]
    assert [b.width_cm for b in found if isinstance(b, Figure)] == [5, 10]
    assert content.lost == {}


def test_a_picture_in_a_table_is_kept_after_it(read: Read) -> None:
    cell = f"<w:tbl><w:tr><w:tc>{p(picture())}</w:tc><w:tc>{{}}</w:tc></w:tr></w:tbl>"
    parts, links = {"word/1.png": png()}, {"image1": "1.png"}
    assert [b.kind for b in blocks(read(cell.format(p(r("x"))), parts, links))] == [
        "table",
        "figure",
    ]
    assert [b.kind for b in blocks(read(cell.format(p("")), parts, links))] == ["figure"]


# Pages and contents


def test_pages_come_from_words_own_marks(read: Read) -> None:
    mark = "<w:lastRenderedPageBreak/>"
    content = read(
        p(r("one") + '<w:r><w:br w:type="page"/></w:r>')
        + p(f"<w:r>{mark}<w:t>two</w:t></w:r>")
        + p(f"<w:r><w:t>two, then </w:t>{mark}<w:t>three</w:t></w:r>")
        + p(r("three"))
        + f"<w:tbl><w:tr><w:tc>{p(f'<w:r>{mark}<w:t>four</w:t></w:r>')}</w:tc>"
        + f"<w:tc>{p(f'<w:r>{mark}<w:t>four too</w:t></w:r>')}</w:tc></w:tr></w:tbl>"
        + p(r("four"))
        + p(r("five"), "<w:pageBreakBefore/>")
    )
    assert [b.page for b in blocks(content)] == [1, 2, 2, 3, 4, 4, 5]
    assert content.pages == 5


def test_without_marks_no_page_is_guessed(read: Read) -> None:
    content = read(p(r("one") + '<w:r><w:br w:type="page"/></w:r>') + p(r("two")))
    assert [b.page for b in blocks(content)] == [None, None]
    assert content.pages is None


def test_only_a_list_that_brains_writes_again_is_left_out(read: Read) -> None:
    def toc(code: str, text: str) -> str:
        return p(
            f"<w:r><w:instrText> TOC {code} </w:instrText></w:r>{r(text)}",
            '<w:pStyle w:val="TOC1"/>',
        )

    content = read(
        toc(r"\o &quot;1-3&quot;", "Title 1")
        + HEADING
        + toc(r"\h \c &quot;Plate&quot;", "Plate 1 of water")
    )
    assert blocks(content)[0] == Contents(of="headings")
    assert texts(content)[1:] == ["Title", "Plate 1 of water"]


# Hostile and odd files


def test_a_broken_file_can_never_be_read(tmp_path: Path) -> None:
    path = tmp_path / "in.docx"
    deep = "<w:p>" * 400 + "</w:p>" * 400
    for data in (b"PK rubbish", make("<w:p>"), make(deep), make(p(r(""))), make("")[:-40]):
        path.write_bytes(data)
        with pytest.raises(CannotRead) as caught:
            read_docx(path)
        assert caught.value.reason in ("broken", "empty")


def test_a_file_in_the_strict_form_is_read(tmp_path: Path) -> None:
    path = tmp_path / "in.docx"
    old, new = "http://schemas.openxmlformats.org/", "http://purl.oclc.org/ooxml/"
    names = f'xmlns:w="{old}wordprocessingml/2006/main"'.replace(old, new).replace("2006/", "")
    body = f"<w:document {names}><w:body>{p(r('Strict'))}</w:body></w:document>"
    path.write_bytes(make("", {"word/document.xml": body}))
    assert texts(read_docx(path)) == ["Strict"]


def test_too_many_cells_pages_or_paragraphs_are_refused(
    read: Read, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = "<w:tr>" + "<w:tc><w:p/></w:tc>" * 60 + "</w:tr>"
    with pytest.raises(CannotRead, match="too_big"):
        read(f"<w:tbl>{row * 900}</w:tbl>")
    with pytest.raises(CannotRead, match="too_big"):
        read(f"<w:tbl><w:tr>{'<w:tc><w:p/></w:tc>' * 64}</w:tr></w:tbl>")
    page = p("<w:r><w:lastRenderedPageBreak/><w:t>x</w:t></w:r>")
    with pytest.raises(CannotRead, match="too_many_pages"):
        read(page * 202)
    monkeypatch.setattr(draft, "MOST_BLOCKS", 3)
    assert len(blocks(read(p(r("x")) * 3))) == 3
    with pytest.raises(CannotRead, match="too_big"):
        read(p(r("x")) * 4)


# The practice files


def counted(text: str) -> Counter[str]:
    return Counter(re.findall(r"\w+", text))


@pytest.mark.parametrize(
    ("name", "pages", "list_numbers"),
    [
        ("1-short-proposal", 13, "1 2 3"),
        ("2-long-dissertation", 122, ""),
        ("3-many-tables", 14, ""),
    ],
)
def test_no_word_of_the_practice_files_is_lost(name: str, pages: int, list_numbers: str) -> None:
    path = PRACTICE / f"{name}.docx"
    content = read_docx(path)
    have: Counter[str] = Counter()
    captions = {"table": 0, "figure": 0}
    for b in blocks(content):
        if isinstance(b, Paragraph):
            have += counted((b.marker or "") + " " + text_of(b))
        elif isinstance(b, Heading):
            have += counted(b.text)
        elif isinstance(b, Table):
            have += counted(" ".join(c.text for row in b.rows for c in row))
        if isinstance(b, Table | Figure) and b.caption:
            captions[b.kind] += 1
            have += counted(f"{b.kind.capitalize()} {captions[b.kind]} {b.caption}")

    # The words as the file holds them, read without the reader. Contents lists are written again.
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode()
    want: Counter[str] = Counter()
    for paragraph in re.findall(r"<w:p[ >].*?</w:p>", xml, re.DOTALL):
        if re.search(r'<w:pStyle w:val="(TOC\d|TableofFigures)"', paragraph):
            continue
        inner = re.sub(r"<w:tab/>", " ", paragraph)
        text = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>| (?=<)", inner))
        want += counted(text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    assert sum(want.values()) > 1000
    assert want - have == Counter()
    assert have - want == counted(list_numbers)  # Word shows these but does not store them.
    assert content.pages == pages  # Word itself says 13, 124 and 16. See sandbox/word_pages.py.


def test_letters_that_lose_their_look_inside_a_table_are_reported(read: Read) -> None:
    def table(look: str) -> DocumentContent:
        cell = f"<w:tc>{p(r('10') + r('3', look))}</w:tc>"
        return read(f"<w:tbl><w:tr>{cell}</w:tr></w:tbl>")

    assert table("<w:b/>").warnings == []
    assert "formulas" in table('<w:vertAlign w:val="superscript"/>').warnings[0]
    assert "Latin names" in table("<w:i/>").warnings[0]
