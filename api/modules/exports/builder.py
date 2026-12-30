"""Write DocumentContent as a Word file that follows the format rules."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any, Literal

from docx import Document, oxml
from docx.document import Document as WordDocument
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_COLOR_INDEX,
    WD_LINE_SPACING,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.oxml.ns import qn
from docx.section import Section as WordSection
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph as WordParagraph

from modules.documents.schemas import (
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Paragraph,
    Section,
    Table,
)
from modules.rule_pack.schemas import FormatRules

# Height of one line of Times New Roman, and of Liberation Serif, for each point of size.
# Fixed line heights make Word and LibreOffice break pages in the same places.
LINE = 1.15
INDENT = Cm(1.0)
MOST_JOINED = 200
"""Rows in one cell. python-docx goes one level deeper for each, and cannot go very deep."""


def _element(tag: str) -> Any:
    """python-docx gives its XML elements no types."""
    return oxml.OxmlElement(tag)  # pyright: ignore


@dataclass(frozen=True)
class Mark:
    """A heading or caption, with the hidden bookmark that finds its page."""

    name: str
    text: str
    level: int
    of: Literal["headings", "tables", "figures"]


@dataclass(frozen=True)
class Restart:
    """A place where page numbers begin again, with the hidden bookmark that finds its page."""

    name: str
    style: Literal["roman", "arabic", "none"]


@dataclass(frozen=True)
class Extra:
    """What only the supervisor's response needs. Blocks are counted from 0 through the document."""

    changed: Mapping[int, str] = field(default_factory=dict[int, str])
    """These blocks get a colour, and a hidden bookmark of this name that finds their page."""
    widths: Mapping[int, Sequence[int]] = field(default_factory=dict[int, Sequence[int]])
    """The columns of these tables are not equal, but share the width like this."""


@dataclass
class Built:
    docx: bytes
    marks: list[Mark]
    restarts: list[Restart]
    changed: list[str]


@dataclass
class _Writer:
    rules: FormatRules
    marks: list[Mark]
    labels: Mapping[str, str]
    for_pdf: bool = False
    doc: WordDocument = field(default_factory=Document)
    next_mark: int = 0

    # Helpers

    def line(self, p: WordParagraph, size: float, spacing: float | None = None) -> None:
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(
            round(size * LINE * (spacing or self.rules.line_spacing), 1)
        )

    def field(self, p: WordParagraph, code: str, shown: str) -> None:
        for kind in ("begin", "code", "separate", "shown", "end"):
            run = p.add_run()
            body: Any = run._r  # pyright: ignore[reportPrivateUsage]
            if kind == "code":
                e = _element("w:instrText")
                e.set(qn("xml:space"), "preserve")
                e.text = code
                body.append(e)
            elif kind == "shown":
                run.text = shown
            else:
                e = _element("w:fldChar")
                e.set(qn("w:fldCharType"), kind)
                body.append(e)

    def bookmark(self, p: WordParagraph) -> None:
        mark = self.marks[self.next_mark]
        self.next_mark += 1
        self.place(p._p, mark.name, self.next_mark)  # pyright: ignore[reportPrivateUsage]

    def place(self, p: Any, name: str, number: int) -> None:
        start, end = _element("w:bookmarkStart"), _element("w:bookmarkEnd")
        for e in (start, end):
            e.set(qn("w:id"), str(number))
        start.set(qn("w:name"), name)
        p.insert(1 if p.pPr is not None else 0, start)
        p.append(end)

    # Set-up

    def styles(self) -> None:
        r = self.rules
        styles: Any = self.doc.styles
        sizes = {"Normal": r.font_size_pt, "Heading 1": r.font_size_pt + 2}
        sizes |= {f"Heading {n}": r.font_size_pt for n in range(2, 7)}
        for name, size in sizes.items():
            style = styles[name]
            style.font.name, style.font.size = r.font, Pt(size)
            fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
            for key in list(fonts.attrib):
                if "heme" in key:
                    del fonts.attrib[key]
            for key in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                fonts.set(qn(key), r.font)
            if name != "Normal":
                style.font.bold = True
                style.font.italic = name not in ("Heading 1", "Heading 2")
                style.font.color.rgb = RGBColor(0, 0, 0)
        settings: Any = self.doc.settings.element
        compat = settings.find(qn("w:compat"))
        if compat is None:
            compat = _element("w:compat")
            settings.append(compat)
        for old in compat.findall(qn("w:compatSetting")):
            if old.get(qn("w:name")) == "compatibilityMode":
                compat.remove(old)
        mode = _element("w:compatSetting")
        for key, value in (
            ("name", "compatibilityMode"),
            ("uri", "http://schemas.microsoft.com/office/word"),
            ("val", "15"),
        ):
            mode.set(qn(f"w:{key}"), value)
        compat.append(mode)

    def section(self, word: WordSection, section: Section, restart: bool) -> None:
        r = self.rules
        wide, high = Cm(r.paper_width_cm), Cm(r.paper_height_cm)
        word.orientation = WD_ORIENT.LANDSCAPE if section.sideways else WD_ORIENT.PORTRAIT
        word.page_width, word.page_height = (high, wide) if section.sideways else (wide, high)
        word.left_margin, word.right_margin = Cm(r.margin_left_cm), Cm(r.margin_right_cm)
        word.top_margin, word.bottom_margin = Cm(r.margin_top_cm), Cm(r.margin_bottom_cm)
        word.footer_distance = Cm(min(1.25, r.margin_bottom_cm / 2))
        word.header_distance = Cm(min(1.25, r.margin_top_cm / 2))
        style = r.front_page_numbers if section.part == "front" else r.body_page_numbers
        sect: Any = word._sectPr  # pyright: ignore[reportPrivateUsage]
        for old in sect.findall(qn("w:pgNumType")):
            sect.remove(old)
        numbers = _element("w:pgNumType")
        numbers.set(qn("w:fmt"), "lowerRoman" if style == "roman" else "decimal")
        if restart:
            numbers.set(qn("w:start"), "1")
        sect.append(numbers)
        word.footer.is_linked_to_previous = False
        footer = word.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if style != "none":
            self.field(footer, "PAGE", "1")

    # Blocks

    def heading(self, b: Heading, first: bool) -> None:
        p = self.doc.add_paragraph(b.text, style=f"Heading {b.level}")
        self.line(p, self.rules.font_size_pt + (2 if b.level == 1 else 0))
        f = p.paragraph_format
        f.keep_with_next, f.keep_together = True, True
        f.space_before, f.space_after = Pt(0 if b.level == 1 else 6), Pt(6)
        if b.level == 1:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            f.page_break_before = not first
        self.bookmark(p)

    def paragraph(self, b: Paragraph) -> None:
        p = self.doc.add_paragraph()
        self.line(p, self.rules.font_size_pt)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.widow_control = True
        if b.layout == "centre":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif self.rules.justify and b.layout != "left":
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if b.layout == "hanging":
            p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = INDENT, -INDENT
        if b.marker:
            p.add_run(b.marker + "\t")
        for run in b.runs:
            r = p.add_run(run.text)
            r.bold, r.italic, r.underline = run.bold or None, run.italic or None, run.underline
            r.font.superscript, r.font.subscript = run.raised or None, run.lowered or None

    def caption(self, kind: Literal["Table", "Figure"], text: str, number: int) -> None:
        p = self.doc.add_paragraph()
        self.line(p, self.rules.font_size_pt, 1.15)
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(6), Pt(6)
        p.paragraph_format.keep_with_next = kind == "Table"
        p.add_run(f"{kind} ")
        self.field(p, f"SEQ {kind} \\* ARABIC", str(number))
        p.add_run(f": {text}")
        for run in p.runs:
            run.bold = True
        self.bookmark(p)

    def table(self, b: Table, width: int, shares: Sequence[int] | None = None) -> None:
        t: Any = self.doc.add_table(rows=len(b.rows), cols=b.columns)
        t.style, t.alignment, t.autofit = "Table Grid", WD_TABLE_ALIGNMENT.CENTER, False
        # Taken once: asking python-docx for one cell at a time rebuilds the whole table.
        cells = t._cells
        shares = shares or [1] * b.columns
        wide = [width * share // sum(shares) for share in shares]
        for column, w in zip(t.columns, wide, strict=True):
            column.width = w
        for n, cell in enumerate(cells):
            cell.width = wide[n % b.columns]
        size = 9 if b.columns > 7 else 10
        taken: set[tuple[int, int]] = set()
        for y, row in enumerate(b.rows):
            x = 0
            for cell in row:
                while (y, x) in taken:
                    x += 1
                last = cells[
                    (y + min(cell.down, MOST_JOINED) - 1) * b.columns + x + cell.across - 1
                ]
                word = cells[y * b.columns + x]
                if cell.down * cell.across > 1:
                    word = word.merge(last)
                taken |= {(y + i, x + j) for i in range(cell.down) for j in range(cell.across)}
                p = word.paragraphs[0]
                self.line(p, size, 1)
                p.paragraph_format.space_after = Pt(0)
                run = p.add_run(cell.text)
                run.font.size, run.bold = Pt(size), (y < b.header_rows) or None
                x += cell.across
        for y, row in enumerate(t.rows):
            properties = row._tr.get_or_add_trPr()
            properties.append(_element("w:cantSplit"))
            if y < b.header_rows:
                properties.append(_element("w:tblHeader"))
        gap = self.doc.add_paragraph()
        self.line(gap, 6, 1)
        gap.paragraph_format.space_after = Pt(4)

    def figure(self, b: Figure, width: int, height: int) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = b.caption is not None
        shape: Any = p.add_run().add_picture(
            BytesIO(b.image), width=min(int(Cm(b.width_cm)), width)
        )
        if shape.height > height:
            shape.width, shape.height = int(shape.width * height / shape.height), height

    def changed(self, elements: Sequence[Any], name: str, number: int) -> None:
        paragraphs = [p for e in elements for p in e.iter(qn("w:p"))]
        for p in paragraphs:
            for run in WordParagraph(p, self.doc._body).runs:  # pyright: ignore[reportPrivateUsage]
                run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        if paragraphs:
            self.place(paragraphs[0], name, number)

    def contents(self, b: Contents, width: int) -> None:
        for mark in (m for m in self.marks if m.of == b.of and m.level <= 3):
            p = self.doc.add_paragraph()
            self.line(p, self.rules.font_size_pt, 1.15)
            f: Any = p.paragraph_format
            f.left_indent, f.space_after = Cm(0.6 * (mark.level - 1)), Pt(2)
            f.right_indent = Cm(1)
            f.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            p.add_run(mark.text + "\t")
            shown = self.labels.get(mark.name, "0")
            if self.for_pdf:  # LibreOffice would turn Roman numbers into 1, 2, 3.
                p.add_run(shown)
            else:
                self.field(p, f"PAGEREF {mark.name} \\h", shown)


def _marks(content: DocumentContent) -> list[Mark]:
    marks: list[Mark] = []
    count = {"tables": 0, "figures": 0}
    for b in (b for s in content.sections for b in s.blocks):
        name = f"brains{len(marks) + 1}"  # LibreOffice changes "_" in names.
        if isinstance(b, Heading):
            marks.append(Mark(name, b.text, b.level, "headings"))
        elif isinstance(b, Table | Figure) and b.caption:
            of: Literal["tables", "figures"] = "tables" if isinstance(b, Table) else "figures"
            count[of] += 1
            label = f"{of[:-1].capitalize()} {count[of]}: {b.caption}"
            marks.append(Mark(name, label, 1, of))
    return marks


def build_docx(
    content: DocumentContent,
    rules: FormatRules,
    labels: Mapping[str, str] | None = None,
    for_pdf: bool = False,
    extra: Extra | None = None,
) -> Built:
    """`labels` gives the page number to print for each mark, once the PDF has shown them."""
    w = _Writer(rules, _marks(content), labels or {}, for_pdf)
    w.styles()
    captions = {"Table": 0, "Figure": 0}
    restarts: list[Restart] = []
    extra = extra or Extra()
    at = -1
    root: Any = w.doc.element
    for i, section in enumerate(content.sections):
        word = w.doc.sections[0] if i == 0 else w.doc.add_section(WD_SECTION.NEW_PAGE)
        restart = i == 0 or section.part != content.sections[i - 1].part
        w.section(word, section, restart)
        before = len(root.body)
        width = int(word.page_width or 0) - int(word.left_margin or 0) - int(word.right_margin or 0)
        height = int(word.page_height or 0) - int(word.top_margin or 0) * 2 - Cm(3)
        height = max(height, Cm(2))
        for j, b in enumerate(section.blocks):
            at, start = at + 1, len(root.body) - 1
            if isinstance(b, Heading):
                w.heading(b, first=j == 0)
            elif isinstance(b, Paragraph):
                w.paragraph(b)
            elif isinstance(b, Contents):
                w.contents(b, width)
            elif isinstance(b, Table):
                if b.caption:
                    captions["Table"] += 1
                    w.caption("Table", b.caption, captions["Table"])
                w.table(b, width, extra.widths.get(at))
            else:
                w.figure(b, width, height)
                if b.caption:
                    captions["Figure"] += 1
                    w.caption("Figure", b.caption, captions["Figure"])
            if at in extra.changed:
                w.changed(list(root.body)[start:-1], extra.changed[at], len(w.marks) * 2 + at + 99)
        if restart and section.blocks:
            style = rules.front_page_numbers if section.part == "front" else rules.body_page_numbers
            restarts.append(Restart(f"restart{len(restarts) + 1}", style))
            # The section's own settings stay last, so its first block is one place earlier.
            first = next(root.body[before - 1].iter(qn("w:p")))
            w.place(first, restarts[-1].name, len(w.marks) + len(restarts))
    out = BytesIO()
    w.doc.save(out)
    return Built(out.getvalue(), w.marks, restarts, list(extra.changed.values()))
