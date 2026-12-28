"""Read a Word file into DocumentContent. Untrusted files are read inside the sandbox only.

No words are lost in silence. Each is in the content, or its part is counted in `lost`.
"""

import re
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from itertools import pairwise
from pathlib import Path
from posixpath import dirname, join, normpath
from typing import Any, Literal

from lxml import etree as lxml_etree  # pyright: ignore

from modules.documents.schemas import (
    MOST_COLUMNS,
    Cell,
    DocumentContent,
    Figure,
    Paragraph,
    Run,
    Table,
)
from sandbox.draft import (
    BULLET,
    LISTS,
    MARKER,
    MOST_PAGES,
    UNKNOWN,
    CannotRead,
    Draft,
    add_run,
    clean,
    trimmed,
    typed_level,
    without_start,
)
from sandbox.numbering import Numbering, W, number, value
from sandbox.pictures import Pictures

etree: Any = lxml_etree  # pyright: ignore
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
PIC = "{http://schemas.openxmlformats.org/drawingml/2006/picture}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
VML = "{urn:schemas-microsoft-com:vml}"
OFFICE = "{urn:schemas-microsoft-com:office:office}"
# Word can also save the "strict" form, which is the same but for these names.
STRICT = {
    b"http://purl.oclc.org/ooxml/wordprocessingml/main": W[1:-1].encode(),
    b"http://purl.oclc.org/ooxml/officeDocument/relationships": R[1:-1].encode(),
    b"http://purl.oclc.org/ooxml/officeDocument/math": MATH[1:-1].encode(),
    b"http://purl.oclc.org/ooxml/drawingml/": b"http://schemas.openxmlformats.org/drawingml/2006/",
}
MOST_XML = 150 * 1024 * 1024
EMU_PER_CM = 360_000
CM = {"pt": 2.54 / 72, "in": 2.54, "cm": 1.0, "mm": 0.1, "px": 2.54 / 96}
OFF = ("0", "false", "off", "none")
PAGE_ONLY = re.compile(r"(?:\b(?:page|of|ukurasa|wa|ya|[ivxlc]+)\b|[\W\d_])*", re.IGNORECASE)
TOC = re.compile(r'\bTOC\b(?:.*?\\c\s*"?(\w+))?')
OF: dict[str, Literal["headings", "tables", "figures"]] = {
    "": "headings",
    "table": "tables",
    "figure": "figures",
}
PLAIN = {W + "t": None, W + "tab": "\t", W + "ptab": "\t", W + "br": " ", W + "cr": " "} | {
    W + "noBreakHyphen": "\u2011",
    W + "softHyphen": "\u00ad",
}
SKIP = {W + name for name in ("pPr", "rPr", "sdtPr", "sdtEndPr", "tblPr", "tblGrid", "tcPr")}
NOTES: dict[str, Literal["footnote", "endnote", "comment"]] = {
    W + "footnoteReference": "footnote",
    W + "endnoteReference": "endnote",
    W + "commentReference": "comment",
}


class _Package:
    """The parts of the file, opened one at a time."""

    def __init__(self, source: Path) -> None:
        self.zip = zipfile.ZipFile(source)
        self.names = set(self.zip.namelist())

    def read(self, name: str) -> bytes:
        if name not in self.names:
            return b""
        if self.zip.getinfo(name).file_size > MOST_XML:
            raise CannotRead("too_big")
        return self.zip.read(name)

    def xml(self, name: str) -> Any | None:
        data = self.read(name)
        if not data:
            return None
        if b"purl.oclc.org" in data[:20_000]:
            for old, new in STRICT.items():
                data = data.replace(old, new)
        parser = etree.XMLParser(resolve_entities=False, no_network=True, remove_comments=True)
        return etree.fromstring(data, parser)

    def links(self, name: str) -> dict[str, tuple[str, str]]:
        """The kind and the full name of each part that this part uses."""
        root = self.xml(join(dirname(name), "_rels", name.rsplit("/", 1)[-1] + ".rels"))
        found: dict[str, tuple[str, str]] = {}
        for link in root if root is not None else ():
            if link.get("TargetMode") != "External":
                target = normpath(join("/", dirname(name), link.get("Target") or "")).lstrip("/")
                kind = (link.get("Type") or "").rsplit("/", 1)[-1]
                found[link.get("Id") or ""] = (kind, target)
        return found


@dataclass(frozen=True)
class _Look:
    """What a style, or the settings on the words themselves, asks for."""

    name: str = ""
    level: int | None = None
    list_id: str | None = None
    list_level: int = 0
    centred: bool | None = None
    hanging: bool | None = None
    bold: bool | None = None
    italic: bool | None = None
    underline: bool | None = None
    place: str | None = None


def _switch(node: Any | None, tag: str) -> bool | None:
    child = node.find(W + tag) if node is not None else None
    return None if child is None else (child.get(W + "val") or "on") not in OFF


def _letters(properties: Any | None) -> dict[str, Any]:
    found = {
        "bold": _switch(properties, "b"),
        "italic": _switch(properties, "i"),
        "underline": _switch(properties, "u"),
        "place": value(properties, "vertAlign"),
    }
    return {name: v for name, v in found.items() if v is not None}


def _shape(properties: Any | None) -> dict[str, Any]:
    found: dict[str, Any] = {}
    if properties is None:
        return found
    if side := value(properties, "jc"):
        found["centred"] = side == "center"
    if (indent := properties.find(W + "ind")) is not None:
        found["hanging"] = (number(indent.get(W + "hanging"), 0) or 0) > 0
    if (level := number(value(properties, "outlineLvl"))) is not None:
        found["level"] = level + 1 if 0 <= level < 9 else 0
    if (items := properties.find(W + "numPr")) is not None:
        if list_id := value(items, "numId"):
            found["list_id"] = list_id
        if (depth := number(value(items, "ilvl"))) is not None:
            found["list_level"] = depth
    return found


class _Styles:
    def __init__(self, root: Any | None) -> None:
        nodes: list[Any] = root.findall(W + "style") if root is not None else []
        self._nodes: dict[str | None, Any] = {node.get(W + "styleId"): node for node in nodes}
        self._looks: dict[str | None, _Look] = {None: _Look()}
        self.usual: str | None = next(
            (
                node.get(W + "styleId")
                for node in nodes
                if node.get(W + "type") == "paragraph" and node.get(W + "default") in ("1", "true")
            ),
            None,
        )

    def look(self, style: str | None) -> _Look:
        chain: list[str | None] = []
        while style in self._nodes and style not in self._looks and style not in chain:
            chain.append(style)
            style = value(self._nodes[style], "basedOn")
        look = self._looks.get(style, _Look())
        for style in reversed(chain):
            node = self._nodes[style]
            name = (value(node, "name") or "").lower()
            changes = _shape(node.find(W + "pPr")) | _letters(node.find(W + "rPr"))
            if found := re.fullmatch(r"heading ([1-9])", name):
                changes.setdefault("level", int(found.group(1)))
            if name == "hyperlink":
                changes.pop("underline", None)
            look = replace(look, name=name, **changes)
            self._looks[style] = look
        return look


@dataclass
class _Line:
    """What one paragraph holds, in order."""

    runs: list[Run] = field(default_factory=list[Run])
    figures: list[Figure] = field(default_factory=list[Figure])
    before: int = 0
    """How many of the pictures come before the first word."""
    page: int | None = None


class _Reader:
    def __init__(self, source: Path) -> None:
        self.package = package = _Package(source)
        main = next((t for k, t in package.links("").values() if k == "officeDocument"), "")
        root = package.xml(main or "word/document.xml")
        body = root.find(W + "body") if root is not None else None
        if body is None:
            raise CannotRead("broken")
        self.body = body
        self.links = package.links(main or "word/document.xml")
        parts = dict(self.links.values())
        self.styles = _Styles(package.xml(parts.get("styles", "")))
        self.numbering = Numbering(package.xml(parts.get("numbering", "")))
        self.pictures = Pictures()
        self.draft = Draft()
        self.listing = False
        self.unnumbered = 0
        self.titled = False
        self.guessed_centre: list[Paragraph] = []
        self.has_marks = next(body.iter(W + "lastRenderedPageBreak"), None) is not None
        self.page = 1
        self.fresh = True
        """A new page has begun and holds nothing yet, so Word's own mark for it adds none."""

    # Before reading

    def tidy(self) -> None:
        """Leaves one copy of each thing, and only what was not deleted."""
        lost = self.draft.lost
        for choice in list(self.body.iter(MC + "AlternateContent")):
            kept = choice.find(MC + "Choice")
            for other in [*choice] if kept is not None else []:
                if other is not kept:
                    choice.remove(other)
        for tag in ("ins", "moveTo"):
            lost["tracked_change"] += sum(1 for _ in self.body.iter(W + tag))
        for tag in ("del", "moveFrom"):
            for node in list(self.body.iter(W + tag)):
                lost["tracked_change"] += 1
                parent = node.getparent()
                if parent.tag == W + "trPr" and (row := parent.getparent()) is not None:
                    node = row
                    parent = row.getparent()
                if parent is not None:
                    parent.remove(node)

    # Pages

    def new_page(self) -> None:
        if not self.fresh or not self.has_marks:
            self.page += 1
        self.fresh = True

    def seen(self, line: _Line) -> None:
        self.fresh = False
        if line.page is None:
            line.page = self.page if self.has_marks else None

    # Words

    def inside(self, node: Any, line: _Line, look: _Look) -> None:
        for e in node:
            tag = e.tag
            if tag in SKIP:
                continue
            if tag == W + "r":
                self.inside(e, line, self.run_look(e, look))
            elif tag in PLAIN:
                self.plain(e, line, look)
            elif tag == W + "sym":
                font, code = e.get(W + "font") or "", e.get(W + "char") or ""
                point = int(code, 16) if re.fullmatch(r"[0-9A-Fa-f]{1,4}", code) else 0xFFFD
                private = point < 0x100 and font.lower().startswith(("symbol", "wingdings"))
                self.write(chr(point + 0xF000 if private else point), line, look, font)
            elif tag == W + "lastRenderedPageBreak":
                self.new_page()
                self.fresh = False
            elif tag in NOTES:
                self.draft.lost[NOTES[tag]] += 1
            elif tag == MATH + "oMath":
                self.draft.lost["equation"] += 1
            elif tag == W + "drawing":
                self.drawing(e, line)
            elif tag in (W + "pict", W + "object"):
                self.old_drawing(e, line)
            elif tag == W + "ddList":
                options = [o.get(W + "val") or "" for o in e.findall(W + "listEntry")]
                chosen = number(value(e, "result"), 0) or 0
                self.write("".join(options[chosen : chosen + 1]), line, look)
            elif tag == W + "tbl":
                self.write(self.flat(e, line), line, look)
            else:
                # A link, a field, a content control or a wrapper that BRAINS does not know.
                self.inside(e, line, look)

    def plain(self, e: Any, line: _Line, look: _Look) -> None:
        text = PLAIN[e.tag]
        if text is None:
            text = (e.text or "").replace("\n", " ")
        elif e.tag == W + "br" and e.get(W + "type") == "page" and self.has_marks:
            self.new_page()
        self.write(text, line, look)

    def write(self, text: str, line: _Line, look: _Look, font: str = "") -> None:
        text = clean(text, font)
        self.draft.symbols += text.count(UNKNOWN)
        if text.strip():
            self.seen(line)
            if not any(r.text.strip() for r in line.runs):
                line.before = len(line.figures)
        run = Run(
            text=text,
            bold=bool(look.bold),
            italic=bool(look.italic),
            underline=bool(look.underline),
            raised=look.place == "superscript",
            lowered=look.place == "subscript",
        )
        add_run(line.runs, run)

    def run_look(self, run: Any, look: _Look) -> _Look:
        properties = run.find(W + "rPr")
        if properties is None:
            return look
        if _switch(properties, "vanish"):
            self.draft.warn("Some words were hidden in the Word file. They are shown here.")
        if style := value(properties, "rStyle"):
            named = self.styles.look(style)
            names = ("bold", "italic", "underline", "place")
            asked = {n: getattr(named, n) for n in names if getattr(named, n) is not None}
            look = replace(look, **asked)
        return replace(look, **_letters(properties))

    # Pictures

    def drawing(self, e: Any, line: _Line) -> None:
        lost, before = self.draft.lost, self.draft.lost.total()
        lost["text_box"] += sum(1 for _ in e.iter(W + "txbxContent"))
        extent = next(e.iter(WP + "extent"), None)
        whole = number(extent.get("cx"), 0) if extent is not None else 0
        pictures = list(e.iter(PIC + "pic"))
        for picture in pictures:
            size = picture.find(f"{PIC}spPr/{A}xfrm/{A}ext")
            wide = whole if len(pictures) == 1 or size is None else number(size.get("cx"), 0)
            blip = next(picture.iter(A + "blip"), None)
            cut = next(picture.iter(A + "srcRect"), None)
            crop = None
            if cut is not None and cut.attrib:
                left, top, right, bottom = (
                    (number(cut.get(side), 0) or 0) / 100_000 for side in ("l", "t", "r", "b")
                )
                crop = (left, top, right, bottom)
            link = blip.get(R + "embed") if blip is not None else None
            self.picture(line, link, (wide or 0) / EMU_PER_CM, crop)
        for data in e.iter(A + "graphicData"):
            uri = data.get("uri") or ""
            if "chart" in uri:
                lost["chart"] += 1
            elif "diagram" in uri:
                lost["drawing"] += 1
        if not pictures and lost.total() == before:
            lost["drawing"] += 1

    def old_drawing(self, e: Any, line: _Line) -> None:
        lost = self.draft.lost
        inside = next(e.iter(OFFICE + "OLEObject"), None)
        if inside is not None:
            kind = (inside.get("ProgID") or "").lower()
            lost["equation" if "equation" in kind else "embedded_file"] += 1
        elif next(e.iter(W + "control"), None) is not None:
            lost["embedded_file"] += 1
        boxes = sum(1 for _ in e.iter(W + "txbxContent"))
        if boxes:
            lost["text_box"] += boxes
        pictures = list(e.iter(VML + "imagedata"))
        for picture in pictures:
            style = picture.getparent().get("style") or ""
            size = re.search(r"(?:^|;)\s*width:\s*([\d.]{1,9})(pt|in|cm|mm|px)", style)
            wide = float(size.group(1)) * CM[size.group(2)] if size else 0
            self.picture(line, picture.get(R + "id"), wide, None, count=inside is None)
        if not pictures and not boxes and inside is None and e.tag == W + "pict":
            lost["drawing"] += 1

    def picture(
        self,
        line: _Line,
        link: str | None,
        wide: float,
        crop: tuple[float, float, float, float] | None,
        *,
        count: bool = True,
    ) -> None:
        _, name = self.links.get(link or "", ("", ""))
        try:
            image = self.pictures.remake(self.package.read(name), crop)
        except ValueError:
            self.draft.lost["picture"] += count
            return
        self.seen(line)
        width = min(wide, 100) if wide > 0 else 12
        line.figures.append(Figure(image=image, width_cm=width, page=line.page))

    # Paragraphs

    def paragraph(self, p: Any) -> None:
        properties = p.find(W + "pPr")
        look = self.styles.look(value(properties, "pStyle") or self.styles.usual)
        look = replace(look, **_shape(properties))
        if _switch(properties, "pageBreakBefore") and self.has_marks:
            self.new_page()
        line = _Line()
        self.inside(p, line, look)
        runs = trimmed(line.runs)
        text = "".join(r.text for r in runs)
        marker, numbered = self.marker(look, bool(text))

        for figure in line.figures[: line.before if text else None]:
            self.draft.figure(figure)
        if found := self.list_of(p):
            of = OF.get((found.group(1) or "").lower())
            self.listing = of is not None
            if of:
                self.draft.contents(of, line.page)
        in_list = look.name.startswith(("toc ", "table of figures")) and look.name != "toc heading"
        if not text or (in_list and self.listing):
            pass  # BRAINS writes these lists again, with its own page numbers.
        else:
            self.listing = False
            self.words(runs, text, look, marker, numbered, line.page)
        if text:
            for figure in line.figures[line.before :]:
                self.draft.figure(figure)

    def list_of(self, p: Any) -> re.Match[str] | None:
        """The instruction for a contents list that Word fills in, if one begins here."""
        codes = "".join(e.text or "" for e in p.iter(W + "instrText"))
        codes += "".join(e.get(W + "instr") or "" for e in p.iter(W + "fldSimple"))
        return TOC.search(codes)

    def marker(self, look: _Look, has_text: bool) -> tuple[str | None, bool]:
        """What Word prints before the words, and whether the paragraph is in a list."""
        named = look.name.startswith(("list number", "list bullet"))
        if look.list_id == "0" or (look.list_id is None and not named):
            return None, False
        marker = self.numbering.next(look.list_id, look.list_level) if look.list_id else None
        if marker is None and look.name.startswith("list bullet"):
            marker = "\u2022"
        self.unnumbered += marker is None and has_text
        return marker or None, True

    def words(
        self,
        runs: list[Run],
        text: str,
        look: _Look,
        marker: str | None,
        numbered: bool,
        page: int | None,
    ) -> None:
        number_first = f"{marker} " if marker and marker != "\u2022" else ""
        bold = all(r.bold for r in runs if r.text.strip())
        listed = text.lower().rstrip(":. ") in LISTS and look.name == "toc heading"
        level = look.level or (1 if listed else None)
        guess = None if level else typed_level(number_first + text, bold)
        if level or guess:
            self.titled = True
            title = re.sub(r"\s+", " ", number_first + text)
            self.draft.heading(level or guess or 1, title, page, unsure=not level)
            return
        layout: Literal["normal", "centre", "hanging"] = "hanging" if look.hanging else "normal"
        if numbered:
            layout = "hanging"
        elif typed := MARKER.match(text) or BULLET.match(text):
            marker, layout = typed.group(1), "hanging"
            runs = without_start(runs, typed.end())
        elif look.centred:
            layout = "centre"
        paragraph = Paragraph(runs=runs, layout=layout, marker=marker, page=page)
        if layout == "normal" and not self.titled and len(text) < 200:
            paragraph.layout = "centre"  # Most likely the title page.
            self.guessed_centre.append(paragraph)
        self.draft.paragraph(paragraph, is_caption=look.name == "caption")

    # Tables

    def flat(self, table: Any, line: _Line) -> str:
        """A table inside a cell, as plain text."""
        self.draft.warn("A table inside another table was kept as plain text.")
        rows = [
            "\t".join(self.cell(c, line) for c in _find(row, "tc")) for row in _find(table, "tr")
        ]
        return "\n".join(rows)

    def cell(self, tc: Any, line: _Line) -> str:
        texts: list[str] = []
        for block in _find(tc, "p", "tbl"):
            if block.tag == W + "tbl":
                texts.append(self.flat(block, line))
                continue
            properties = block.find(W + "pPr")
            look = self.styles.look(value(properties, "pStyle") or self.styles.usual)
            look = replace(look, **_shape(properties))
            own = _Line(page=line.page)
            self.inside(block, own, look)
            line.page = own.page
            line.figures += own.figures
            text = "".join(r.text for r in own.runs).strip()
            if any(r.text.strip() and (r.italic or r.raised or r.lowered) for r in own.runs):
                self.draft.warn(
                    "Italic, raised and lowered letters inside tables are now plain. "
                    "Check any formulas and Latin names."
                )
            marker, _ = self.marker(look, bool(text))
            texts.append(f"{marker or ''} {text}".strip())
        return "\n".join(texts).strip("\n")

    def table(self, node: Any) -> None:
        line = _Line()
        rows: list[list[Cell]] = []
        above: dict[int, tuple[Cell, int]] = {}  # The open cell that starts in each column.
        headers, columns, cells = 0, 1, 0
        for row in _find(node, "tr"):
            y, x = len(rows), 0
            made: list[Cell] = []
            still: dict[int, tuple[Cell, int]] = {}
            properties = row.find(W + "trPr")
            headers += headers == y and bool(_switch(properties, "tblHeader"))
            skipped = min(number(value(properties, "gridBefore"), 0) or 0, MOST_COLUMNS)
            if skipped > 0:
                made.append(Cell(text="", across=skipped))
                x = skipped
            first, last = self.page, self.page
            for tc in _find(row, "tc"):
                self.page = first  # Cells in one row stand side by side, on the same pages.
                text = self.cell(tc, line)
                last = max(last, self.page)
                settings = tc.find(W + "tcPr")
                across = max(number(value(settings, "gridSpan"), 1) or 1, 1)
                if x + across > MOST_COLUMNS:
                    raise CannotRead("too_big")
                joined = settings.find(W + "vMerge") if settings is not None else None
                begins = joined is not None and joined.get(W + "val") == "restart"
                open_cell = above.get(x)
                if joined is not None and not begins and open_cell and open_cell[1] == across:
                    cell = open_cell[0]
                    cell.down += 1
                    if text:
                        cell.text = f"{cell.text}\n{text}".strip("\n")
                else:
                    cell = Cell(text=text, across=across)
                    made.append(cell)
                if joined is not None:
                    still[x] = (cell, across)
                x += across
            self.page = last
            above = still
            rows.append(made)
            columns = max(columns, x)
            cells += columns
            if cells > 50_000:
                raise CannotRead("too_big")
        if rows and (any(c.text for row in rows for c in row) or not line.figures):
            spans = max((c.down for c in rows[0]), default=1)
            self.draft.table(
                Table(rows=rows, columns=columns, header_rows=max(headers, spans), page=line.page)
            )
        for figure in line.figures:
            self.draft.figure(figure)

    # The whole file

    def read(self) -> DocumentContent:
        self.tidy()
        breaks = [
            e for e in self.body.iter(W + "sectPr") if e.getparent().tag != W + "sectPrChange"
        ]
        own = breaks[-1] if breaks and breaks[-1].getparent() is self.body else None
        following = dict(pairwise(breaks))
        for block in _find(self.body, "p", "tbl"):
            if block.tag == W + "tbl":
                self.listing = False
                self.table(block)
                continue
            self.paragraph(block)
            if (ends := block.find(f"{W}pPr/{W}sectPr")) is not None:
                self.end_section(ends, following.get(ends))
            if self.has_marks and self.page > MOST_PAGES:
                raise CannotRead("too_many_pages")
        self.draft.end_section(*_settings(own))
        lost = self.draft.lost
        lost["header_or_footer"] = self.headers(breaks)
        lost["equation"] += sum(
            1
            for e in self.body.iter(MATH + "oMath")
            if next(e.iterancestors(W + "p"), None) is None
        )
        lost["embedded_file"] += sum(1 for _ in self.body.iter(W + "altChunk"))
        for kind in [kind for kind, count in lost.items() if count < 1]:
            del lost[kind]
        if self.unnumbered:
            self.draft.warn("Some automatic list numbers could not be worked out. Check the lists.")
        if not self.titled:
            for paragraph in self.guessed_centre:
                paragraph.layout = "normal"
        return self.draft.finish(self.page if self.has_marks else None)

    def end_section(self, ends: Any, after: Any | None) -> None:
        runs_on = value(after, "type") == "continuous"
        if not (runs_on and _settings(after) == _settings(ends)):
            self.draft.end_section(*_settings(ends))
        if not runs_on and self.has_marks:
            self.new_page()

    def headers(self, breaks: list[Any]) -> int:
        """How many headers and footers say more than the page number."""
        used = {
            self.links.get(e.get(R + "id") or "", ("", ""))[1]
            for section in breaks
            for e in section
            if e.tag in (W + "headerReference", W + "footerReference")
        }
        found = 0
        for name in used:
            root = self.package.xml(name)
            if root is None:
                continue
            text = " ".join(e.text or "" for e in root.iter(W + "t"))
            pictures = next(root.iter(A + "blip", VML + "imagedata"), None) is not None
            found += pictures or not PAGE_ONLY.fullmatch(text)
        return found


def _find(node: Any, *names: str) -> Iterator[Any]:
    """The nearest of these inside a node, also when a content control wraps them."""
    tags = {W + name for name in names}
    for e in node:
        if e.tag in tags:
            yield e
        elif e.tag not in SKIP:
            yield from _find(e, *names)


def _settings(section: Any | None) -> tuple[Literal["front", "body"], bool]:
    numbers = section.find(W + "pgNumType") if section is not None else None
    form = numbers.get(W + "fmt") if numbers is not None else None
    size = section.find(W + "pgSz") if section is not None else None
    sideways = size is not None and size.get(W + "orient") == "landscape"
    return ("front" if form in ("lowerRoman", "upperRoman") else "body"), sideways


def read_docx(source: Path) -> DocumentContent:
    try:
        return _Reader(source).read()
    except (
        *(zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, KeyError),
        *(etree.XMLSyntaxError, RecursionError),
    ) as error:
        raise CannotRead("broken") from error
