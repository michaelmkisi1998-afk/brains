"""Read a Word file into DocumentContent. Untrusted files are read inside the sandbox only."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

from docx import Document
from docx.document import Document as WordDocument
from docx.oxml.ns import qn
from docx.table import Table as WordTable
from docx.text.paragraph import Paragraph as WordParagraph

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

EMU_PER_CM = 360_000
TYPED_HEADING = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+\S")
TYPED_LIST = re.compile(r"^((?:[ivxlc]+|\d+|[a-z])[.)])\s+", re.IGNORECASE)
CAPTION = re.compile(r"^(Table|Figure)\s+[\d.]+\s*[:.]\s*(.+)$", re.IGNORECASE)
LISTS: dict[str, Literal["headings", "tables", "figures"]] = {
    "table of contents": "headings",
    "contents": "headings",
    "list of tables": "tables",
    "list of figures": "figures",
}


def _style(p: WordParagraph) -> str:
    return (p.style.name or "").lower() if p.style else ""


def _runs(p: WordParagraph) -> list[Run]:
    runs: list[Run] = []
    for r in p.runs:
        if not r.text:
            continue
        run = Run(
            text=r.text.replace("\n", " "),
            bold=bool(r.bold),
            italic=bool(r.italic),
            underline=bool(r.underline),
            raised=bool(r.font.superscript),
            lowered=bool(r.font.subscript),
        )
        if runs and runs[-1].model_copy(update={"text": ""}) == run.model_copy(update={"text": ""}):
            runs[-1] = run.model_copy(update={"text": runs[-1].text + run.text})
        else:
            runs.append(run)
    return runs


def _table(t: WordTable) -> Table:
    grid: list[list[tuple[int, Cell, bool]]] = []
    for row in t.rows:
        at, cells = 0, list[tuple[int, Cell, bool]]()
        line: Any = row._tr  # pyright: ignore[reportPrivateUsage]
        for tc in line.tc_lst:
            text = "\n".join("".join(x.text or "" for x in p.iter(qn("w:t"))) for p in tc.p_lst)
            cells.append((at, Cell(text=text, across=tc.grid_span), tc.vMerge == "continue"))
            at += tc.grid_span
        grid.append(cells)
    for y, row in enumerate(grid):
        for at, cell, continued in row:
            if continued:
                continue
            for below in grid[y + 1 :]:
                if not any(a == at and c for a, _, c in below):
                    break
                cell.down += 1
    columns = max((sum(c.across for _, c, _ in row) for row in grid), default=1)
    spans = max((c.down for _, c, _ in grid[0]), default=1) if grid else 1
    return Table(
        rows=[[c for _, c, continued in row if not continued] for row in grid],
        columns=columns,
        header_rows=min(spans, len(grid)),
    )


def _figure(p: WordParagraph) -> Figure | None:
    body: Any = p._p  # pyright: ignore[reportPrivateUsage]
    blip = next(body.iter(qn("a:blip")), None)
    extent = next(body.iter(qn("wp:extent")), None)
    link = blip.get(qn("r:embed")) if blip is not None else None
    if link is None or extent is None:
        return None
    return Figure(
        image=p.part.related_parts[link].blob, width_cm=int(extent.get("cx")) / EMU_PER_CM
    )


def _elements(doc: WordDocument) -> Iterator[tuple[WordParagraph | WordTable, Any]]:
    """Each paragraph or table, with the section break that ends after it, if any."""
    for item in doc.iter_inner_content():
        ends = None
        if isinstance(item, WordParagraph):
            ends = item._p.find(f"{qn('w:pPr')}/{qn('w:sectPr')}")  # pyright: ignore
        yield item, ends


def _settings(sect: Any) -> tuple[Literal["front", "body"], bool]:
    numbers = sect.find(qn("w:pgNumType"))
    fmt = numbers.get(qn("w:fmt")) if numbers is not None else None
    size = sect.find(qn("w:pgSz"))
    sideways = size is not None and size.get(qn("w:orient")) == "landscape"
    return ("front" if fmt in ("lowerRoman", "upperRoman") else "body"), sideways


def _paragraph(p: WordParagraph, before_first_heading: bool, counter: list[int]) -> Paragraph:
    runs, style = _runs(p), _style(p)
    if "list number" in style:
        counter[0] += 1
        return Paragraph(runs=runs, layout="hanging", marker=f"{counter[0]}.")
    counter[0] = 0
    if "list bullet" in style:
        return Paragraph(runs=runs, layout="hanging", marker="\u2022")
    if typed := TYPED_LIST.match(p.text):
        rest = len(typed.group(0))
        cut = [*runs]
        while cut and rest >= len(cut[0].text):
            rest -= len(cut.pop(0).text)
        if cut:
            cut[0] = cut[0].model_copy(update={"text": cut[0].text[rest:]})
            return Paragraph(runs=cut, layout="hanging", marker=typed.group(1))
    centred = p.alignment is not None and int(p.alignment) == 1
    if centred or before_first_heading:
        return Paragraph(runs=runs, layout="centre")
    form: Any = p.paragraph_format
    indent = form.first_line_indent
    return Paragraph(runs=runs, layout="hanging" if indent is not None and indent < 0 else "normal")


def read_docx(source: Path) -> DocumentContent:
    doc = Document(str(source))
    sections: list[Section] = []
    warnings: list[str] = []
    blocks: list[Block] = []
    caption: str | None = None
    seen_heading, counter = False, [0]

    for item, ends in _elements(doc):
        if isinstance(item, WordTable):
            blocks.append(_table(item).model_copy(update={"caption": caption}))
            caption = None
        else:
            text, style = item.text.strip(), _style(item)
            level = re.match(r"heading (\d)", style)
            typed = TYPED_HEADING.match(text)
            is_typed = bool(typed and len(text) < 120 and all(r.bold for r in item.runs if r.text))
            found = CAPTION.match(text)
            if style.startswith(("toc ", "table of figures")):
                pass  # BRAINS writes these lists again, with its own page numbers.
            elif figure := _figure(item):
                blocks.append(figure)
            elif text and (level or (typed and is_typed)):
                seen_heading = True
                counter[0] = 0
                depth = int(level.group(1)) if level else typed.group(1).count(".") + 1  # type: ignore[union-attr]
                if not level:
                    warnings.append(f'"{text}" was typed as bold text. It is now a heading.')
                blocks.append(Heading(level=min(depth, 6), text=text))
                if text.lower() in LISTS:
                    blocks.append(Contents(of=LISTS[text.lower()]))
            elif found and found.group(1).lower() == "table":
                caption = found.group(2)
            elif found and blocks and isinstance(blocks[-1], Figure):
                blocks[-1] = blocks[-1].model_copy(update={"caption": found.group(2)})
            elif text:
                blocks.append(_paragraph(item, not seen_heading, counter))
        if ends is not None:
            part, sideways = _settings(ends)
            sections.append(Section(part=part, sideways=sideways, blocks=blocks))
            blocks = []
    root: Any = doc.element
    part, sideways = _settings(root.body.sectPr)
    sections.append(Section(part=part, sideways=sideways, blocks=blocks))
    return DocumentContent(sections=[s for s in sections if s.blocks], warnings=warnings)
