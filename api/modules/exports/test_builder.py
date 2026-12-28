from io import BytesIO
from pathlib import Path
from time import process_time
from typing import Any

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from PIL import Image

from modules.documents.schemas import (
    Block,
    Cell,
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Run,
    Section,
    Table,
)
from modules.exports.builder import build_docx
from modules.rule_pack.schemas import FormatRules

COMMON = Path(__file__).parents[1] / "rule_pack" / "common_format.json"


@pytest.fixture
def rules() -> FormatRules:
    return FormatRules.model_validate_json(COMMON.read_text(encoding="utf-8"))


def content() -> DocumentContent:
    table = Table(
        caption="Water",
        columns=3,
        header_rows=2,
        rows=[
            [Cell(text="Group", down=2), Cell(text="Season", across=2)],
            [Cell(text="Dry"), Cell(text="Wet")],
            [Cell(text="A"), Cell(text="1"), Cell(text="2")],
        ],
    )
    front: list[Block] = [Heading(level=1, text="CONTENTS"), Contents(of="headings")]
    body: list[Block] = [
        Heading(level=1, text="ONE"),
        Paragraph(runs=[Run(text="Text "), Run(text="bold", bold=True)]),
        table,
        Heading(level=1, text="TWO"),
    ]
    wide: list[Block] = [Heading(level=2, text="2.1 Wide")]
    return DocumentContent(
        sections=[
            Section(part="front", blocks=front),
            Section(part="body", blocks=body),
            Section(part="body", sideways=True, blocks=wide),
        ]
    )


def test_page_follows_the_common_rules(rules: FormatRules) -> None:
    doc = Document(BytesIO(build_docx(content(), rules).docx))
    page = doc.sections[0]
    assert page.left_margin is not None
    assert page.right_margin is not None
    assert abs(page.left_margin - Cm(4)) < 1000
    assert abs(page.right_margin - Cm(2.5)) < 1000
    text: Any = next(p for p in doc.paragraphs if p.text == "Text bold")
    assert text.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY
    # 12 points x 1.15 line height x 1.5 spacing = 20.7 points.
    assert text.paragraph_format.line_spacing == Pt(20.7)
    assert doc.styles["Normal"].font.name == "Times New Roman"  # type: ignore[attr-defined]


def test_a_school_with_other_rules_gets_them(rules: FormatRules) -> None:
    school = rules.model_copy(update={"margin_left_cm": 2.5, "line_spacing": 2, "justify": False})
    doc = Document(BytesIO(build_docx(content(), school).docx))
    text: Any = next(p for p in doc.paragraphs if p.text == "Text bold")
    assert abs((doc.sections[0].left_margin or 0) - Cm(2.5)) < 1000
    assert text.paragraph_format.line_spacing == Pt(27.6)
    assert text.alignment is None


def test_page_numbers_restart_only_when_the_body_starts(rules: FormatRules) -> None:
    doc = Document(BytesIO(build_docx(content(), rules).docx))
    found = [s._sectPr.xpath("./w:pgNumType")[0].attrib.values() for s in doc.sections]  # type: ignore[attr-defined]
    assert [list(x) for x in found] == [["lowerRoman", "1"], ["decimal", "1"], ["decimal"]]
    assert (doc.sections[2].page_width or 0) > (doc.sections[2].page_height or 0)


def test_contents_shows_the_page_numbers_it_is_given(rules: FormatRules) -> None:
    built = build_docx(content(), rules)
    assert [m.text for m in built.marks] == ["CONTENTS", "ONE", "Table 1: Water", "TWO", "2.1 Wide"]
    again = build_docx(content(), rules, {built.marks[3].name: "7"})
    assert "TWO\t7" in [p.text for p in Document(BytesIO(again.docx)).paragraphs]


def test_joined_cells_stay_joined(rules: FormatRules) -> None:
    t = Document(BytesIO(build_docx(content(), rules).docx)).tables[0]
    assert t.cell(0, 0)._tc is t.cell(1, 0)._tc  # type: ignore[attr-defined]
    assert t.cell(0, 1)._tc is t.cell(0, 2)._tc  # type: ignore[attr-defined]
    assert t.cell(2, 2).text == "2"


def test_extreme_shapes_can_still_be_built(rules: FormatRules) -> None:
    out = BytesIO()
    Image.new("RGB", (10, 40), "red").save(out, "PNG")
    tall = Table(columns=1, rows=[[Cell(text="a", down=3000)], *[[] for _ in range(2999)]])
    small = rules.model_copy(
        update={"paper_width_cm": 14, "margin_top_cm": 6, "margin_bottom_cm": 6}
    )
    figure = Figure(image=out.getvalue(), width_cm=5)
    parts = [
        Section(part="body", blocks=[tall]),
        Section(part="body", sideways=True, blocks=[figure]),
    ]
    doc = Document(BytesIO(build_docx(DocumentContent(sections=parts), small).docx))
    assert doc.tables[0].cell(0, 0).text == "a"
    assert doc.inline_shapes[0].height > 0


def test_a_long_table_is_quick(rules: FormatRules) -> None:
    rows = [[Cell(text=f"{y}.{x}") for x in range(8)] for y in range(300)]
    long = DocumentContent(
        sections=[Section(part="body", blocks=[Table(columns=8, header_rows=1, rows=rows)])]
    )
    started = process_time()
    build_docx(long, rules)
    assert process_time() - started < 10
