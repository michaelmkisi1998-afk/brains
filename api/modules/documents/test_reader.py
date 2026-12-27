from io import BytesIO
from pathlib import Path

from docx import Document
from docx.shared import Cm
from PIL import Image

from modules.documents.reader import read_docx
from modules.documents.schemas import Contents, Figure, Heading, Paragraph, Table


def save(doc: object, tmp_path: Path) -> Path:
    path = tmp_path / "in.docx"
    doc.save(str(path))  # type: ignore[attr-defined]
    return path


def test_headings_lists_and_text(tmp_path: Path) -> None:
    doc = Document()
    doc.add_paragraph("My title")
    doc.add_heading("CHAPTER ONE", 1)
    doc.add_paragraph("Plain ").add_run("bold").bold = True
    doc.add_paragraph("First", style="List Number")
    doc.add_paragraph("Second", style="List Number")
    doc.add_paragraph("ii.  Typed item")
    blocks = read_docx(save(doc, tmp_path)).sections[0].blocks

    assert [b.kind for b in blocks] == ["paragraph", "heading", *["paragraph"] * 4]
    assert isinstance(blocks[0], Paragraph)
    assert blocks[0].layout == "centre"
    assert isinstance(blocks[2], Paragraph)
    assert [(r.text, r.bold) for r in blocks[2].runs] == [("Plain ", False), ("bold", True)]
    items = [b for b in blocks[3:] if isinstance(b, Paragraph)]
    assert [(b.marker, b.runs[0].text) for b in items] == [
        ("1.", "First"),
        ("2.", "Second"),
        ("ii.", "Typed item"),
    ]


def test_typed_heading_is_found_and_reported(tmp_path: Path) -> None:
    doc = Document()
    doc.add_paragraph().add_run("2.3 Research Gap").bold = True
    doc.add_paragraph("2.3 litres were used each day.")
    content = read_docx(save(doc, tmp_path))

    assert content.sections[0].blocks[0] == Heading(level=2, text="2.3 Research Gap")
    assert content.sections[0].blocks[1].kind == "paragraph"
    assert "Research Gap" in content.warnings[0]


def test_joined_cells_and_caption(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("Results", 1)
    doc.add_paragraph("Table 3: Water use")
    t = doc.add_table(rows=3, cols=3)
    t.cell(0, 0).merge(t.cell(1, 0)).text = "Group"
    t.cell(0, 1).merge(t.cell(0, 2)).text = "Season"
    table = read_docx(save(doc, tmp_path)).sections[0].blocks[1]

    assert isinstance(table, Table)
    assert table.caption == "Water use"
    assert (table.columns, table.header_rows) == (3, 2)
    assert (table.rows[0][0].down, table.rows[0][1].across) == (2, 2)
    assert [len(row) for row in table.rows] == [2, 2, 3]


def test_figure_and_contents(tmp_path: Path) -> None:
    picture = BytesIO()
    Image.new("RGB", (20, 10)).save(picture, "PNG")
    doc = Document()
    doc.add_heading("LIST OF FIGURES", 1)
    doc.add_paragraph().add_run().add_picture(BytesIO(picture.getvalue()), width=Cm(5))
    doc.add_paragraph("Figure 1: A small picture")
    blocks = read_docx(save(doc, tmp_path)).sections[0].blocks

    assert blocks[1] == Contents(of="figures")
    assert isinstance(blocks[2], Figure)
    assert blocks[2].image == picture.getvalue()
    assert blocks[2].caption == "A small picture"
    assert round(blocks[2].width_cm, 2) == 5
