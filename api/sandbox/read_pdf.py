"""Read a PDF into DocumentContent. A PDF only says where each letter stands, so headings and
paragraphs are worked out from the look of the page, and every heading is marked as unsure."""

import io
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from statistics import median
from typing import Any, Literal, cast

import pdfplumber as pdfplumber_typed
import pypdfium2 as pdfium_typed  # pyright: ignore[reportMissingTypeStubs]
import pypdfium2.raw as raw_typed  # pyright: ignore[reportMissingTypeStubs]
from PIL import Image

from modules.documents.schemas import DocumentContent, Figure, Paragraph, Run, Table
from sandbox.draft import (
    BULLET,
    CAPTION,
    LISTS,
    MARKER,
    MOST_PAGES,
    TITLES,
    UNKNOWN,
    CannotRead,
    Draft,
    add_run,
    clean,
    trimmed,
    typed_level,
    without_start,
)
from sandbox.page_lines import Box, Grid, Line, Word, grid_of, lines_of
from sandbox.pictures import Pictures
from sandbox.read_scan import Scan, is_blank, read_scans

pdfplumber: Any = pdfplumber_typed
pdfium: Any = pdfium_typed
pdfium_c: Any = raw_typed
CM_PER_POINT = 2.54 / 72
SCAN_DOTS = 300
PICTURE_DOTS = 200
MOST_SIDE = 3600
FEW_LETTERS = 150
"""A page that is mostly a picture and has fewer letters than this may be a scan."""
MOST_EDGES = 20_000
EDGE = 0.12
"""The share of the page at the top and bottom where running titles and page numbers stand."""
ENTRY = re.compile(r"^.*?\S(?:(?:\s*[.\u2026\u00b7_]){4,}\s*|\t)(?:[ivxlc]+|\d{1,4})$", re.I)
PAGE_NUMBER = re.compile(r"^[-\u2013\s]*(?:page\s+)?([ivxlc]+|\d{1,4})[-\u2013\s]*$", re.I)
END = re.compile(r"[.?!:;][\"'\u201d\u2019)\]]*$")
BOOK_CHAPTER = re.compile(r"^(?:chapter|sura ya)\s+(?:one|1|i|kwanza)\b", re.I)


@dataclass
class _Page:
    number: int
    width: float
    height: float
    lines: list[Line] = field(default_factory=list[Line])
    grids: list[Grid] = field(default_factory=list[Grid])
    pictures: list[tuple[Box, bytes]] = field(default_factory=list[tuple[Box, bytes]])
    maybe_scan: bool = False
    scanned: bool = False
    roman: bool = False
    column: tuple[float, float] = (0, 0)
    """Where the text begins and ends across the page."""

    @cached_property
    def pitch(self) -> float:
        """The usual step from one line to the next."""
        steps = [b.base - a.base for a, b in zip(self.lines, self.lines[1:], strict=False)]
        steps = [s for s in steps if 5 < s < 60]
        return median(steps) if len(steps) > 5 else 0


Item = Line | Grid | tuple[Box, bytes]


class _Reader:
    def __init__(self, source: Path, before_scans: Callable[[], None]) -> None:
        self.source = source
        self.before_scans = before_scans
        self.draft = Draft()
        self.pictures = Pictures()
        self.pages: list[_Page] = []
        self.used_ocr = False
        self.body_size = 12.0
        self.pitch = 0.0
        self.sizes: list[float] = []
        self.known: set[str] = set()
        self.listing = False
        self.named = False
        self.level = 1

    def read(self) -> DocumentContent:
        with pdfium.PdfDocument(self.source) as drawn:
            if len(drawn) > MOST_PAGES:
                raise CannotRead("too_many_pages")
            if files := drawn.count_attachments():
                self.draft.lost["embedded_file"] = files
            with pdfplumber.open(self.source) as pdf:
                for n in range(len(drawn)):
                    self.pages.append(self.open_page(pdf, drawn, n))
            self.scans(drawn)
        self.remove_edges()
        self.measure()
        self.write()
        return self.draft.finish(len(self.pages), used_ocr=self.used_ocr)

    # One page

    def open_page(self, pdf: Any, drawn: Any, n: int) -> _Page:
        shown = drawn[n]
        page = _Page(n + 1, *shown.get_size())
        try:
            source = pdf.pages[n]
            if not _reads_across(source):
                source, shown = self.turn(source, drawn, n)
                page.width, page.height = shown.get_size()
            words = _words(source)
            pictures = _picture_boxes(source)
            cells, drawing = _ruled(source, pictures)
            self.count_notes(source)
            source.close()
        except (MemoryError, RecursionError):
            raise
        except Exception:  # The letters are damaged, but the page can still be looked at.
            page.maybe_scan = page.scanned = True
            return page
        letters = "".join(w.text for w in words)
        cover = max(((b[2] - b[0]) * (b[3] - b[1]) for b in pictures), default=0) / (
            page.width * page.height
        )
        strange = letters.count(UNKNOWN) / max(len(letters), 1)
        hidden = cover > 0.5 and bool(letters) and _is_hidden(shown)
        page.scanned = hidden or (strange > 0.3 and len(letters) > 20)
        page.maybe_scan = page.scanned or (cover > 0.5 and len(letters) < FEW_LETTERS)
        page.maybe_scan |= not letters and drawing > 200
        if page.scanned:
            return page
        self.draft.symbols += letters.count(UNKNOWN)
        for table in cells:
            grid = grid_of(table, _within(words, table), n + 1)
            if grid:
                page.grids.append(grid)
                words = [w for w in words if not _in(w, grid.box)]
        page.lines = lines_of(words, n + 1)
        if drawing and not page.maybe_scan:
            self.draft.lost["drawing"] += 1
        if pictures and not page.maybe_scan:
            self.take_pictures(page, shown, pictures)
        return page

    def turn(self, source: Any, drawn: Any, n: int) -> tuple[Any, Any]:
        """A page whose words run up, down or upside down, turned so that they run across."""
        for angle in (90, 270, 180):
            one = pdfium.PdfDocument.new()
            one.import_pages(drawn, [n])
            shown = one[0]
            shown.set_rotation((shown.get_rotation() + angle) % 360)
            copy = io.BytesIO()
            one.save(copy)
            copy.seek(0)
            turned = pdfplumber.open(copy).pages[0]
            if _reads_across(turned):
                return turned, shown
        return source, drawn[n]

    def take_pictures(self, page: _Page, shown: Any, boxes: list[Box]) -> None:
        image = _draw(shown, PICTURE_DOTS, grey=False)[0]
        wide, high = image.width / page.width, image.height / page.height
        for box in boxes:
            if box[2] - box[0] < 8 or box[3] - box[1] < 8:
                self.draft.lost["picture"] += 1
                continue
            cut = image.crop(
                (int(box[0] * wide), int(box[1] * high), int(box[2] * wide), int(box[3] * high))
            )
            try:
                page.pictures.append((box, self.pictures.save(cut)))
            except ValueError:
                self.draft.lost["picture"] += 1

    def count_notes(self, source: Any) -> None:
        kinds: dict[str, Literal["comment", "text_box", "embedded_file"]] = {
            "Text": "comment",
            "Highlight": "comment",
            "FreeText": "text_box",
            "FileAttachment": "embedded_file",
        }
        for note in source.annots:
            data = note["data"]
            kind = str(data.get("Subtype")).strip("/'")
            if kind in kinds:
                self.draft.lost[kinds[kind]] += 1
            elif kind == "Widget" and data.get("V") not in (None, b""):
                self.draft.lost["text_box"] += 1

    # Scans

    def scans(self, drawn: Any) -> None:
        wanted = [page for page in self.pages if page.maybe_scan]
        if wanted:
            self.before_scans()
        for start in range(0, len(wanted), 4):
            images: list[tuple[Image.Image, float]] = []
            some = wanted[start : start + 4]
            for page in some:
                images.append(_draw(drawn[page.number - 1], SCAN_DOTS, grey=True))
            for page, image, scan in zip(some, images, read_scans(images), strict=True):
                self.use_scan(page, drawn, image[0], scan)
        if self.used_ocr:
            self.draft.warn(
                "Some pages are pictures, so their words were read by a program and may be wrong. "
                "Unsure words are marked. Pictures and table lines on those pages are not kept."
            )

    def use_scan(self, page: _Page, drawn: Any, image: Image.Image, scan: Scan | None) -> None:
        words = scan.words if scan else []
        typed = sum(len(line.words) for line in page.lines) + sum(
            len(c.text.split()) for g in page.grids for row in g.rows for c in row
        )
        if words and (page.scanned or len(words) > typed + 5):
            self.used_ocr = page.scanned = True
            page.grids = []
            if scan and scan.on_its_side:
                page.width, page.height = page.height, page.width
            for w in words:
                w.text = clean(w.text)
            page.lines = lines_of([w for w in words if w.text], page.number)
            return
        if typed and not page.scanned:  # A page of typed words around a large picture.
            self.look_again(page, drawn)
            return
        if is_blank(image):
            return
        self.draft.lost["page"] += 1
        self.look_again(page, drawn, whole=True)

    def look_again(self, page: _Page, drawn: Any, *, whole: bool = False) -> None:
        """Keeps the pictures of a page that is no scan, or one that nobody can read."""
        if whole:
            boxes = [(0.0, 0.0, page.width, page.height)]
        else:
            with pdfplumber.open(self.source, pages=[page.number]) as pdf:
                boxes = _picture_boxes(pdf.pages[0])
        self.take_pictures(page, drawn[page.number - 1], boxes)

    # The whole document

    def remove_edges(self) -> None:
        """Running titles and page numbers. BRAINS writes its own."""
        titles: dict[tuple[str, int], list[tuple[_Page, Line]]] = {}
        numbers: dict[tuple[str, int], list[tuple[_Page, Line]]] = {}
        for page in self.pages:
            edge = [x for x in page.lines if x.base < EDGE * page.height]
            edge = edge[:3] + [x for x in page.lines if x.top > (1 - EDGE) * page.height][-3:]
            for line in edge:
                if found := PAGE_NUMBER.match(line.text):
                    shown = found.group(1).lower()
                    roman = not shown.isdigit()
                    count = _roman(shown) if roman else int(shown)
                    key = ("roman" if roman else "digits", count - page.number)
                    numbers.setdefault(key, []).append((page, line))
                    continue
                name = re.sub(r"\d+", "#", line.text.lower())
                titles.setdefault((name, round(line.base / 8)), []).append((page, line))
        enough = max(2, min(3, len(self.pages)))
        gone: set[int] = set()
        names: set[str] = set()
        for (name, _), found in titles.items():
            if len({page.number for page, _ in found}) >= enough:
                names.add(name)
                gone |= {id(line) for _, line in found}
        for (kind, _), found in numbers.items():
            if len({page.number for page, _ in found}) >= 2:
                names.add("#")
                gone |= {id(line) for _, line in found}
                for page, _ in found:
                    page.roman |= kind == "roman"
        for page in self.pages:
            page.lines = [line for line in page.lines if id(line) not in gone]
        if names:
            self.draft.lost["header_or_footer"] = len(names)

    def measure(self) -> None:
        columns = {page.number: _column(page) for page in self.pages}
        for page in self.pages:
            alike = [
                column
                for p in self.pages
                if (column := columns[p.number]) and abs(p.width - page.width) < 2
            ]
            starts = min((x.x0 for x in page.lines), default=0)
            ends = max((x.x1 for x in page.lines), default=page.width)
            if own := columns[page.number]:
                page.column = own
            elif alike:
                page.column = (median(c[0] for c in alike), median(c[1] for c in alike))
            else:  # Only short lines, so the right margin is taken to be like the left one.
                page.column = (starts, max(ends, page.width - starts))
        sizes = Counter[float]()
        for page in self.pages:
            for line in page.lines:
                sizes[round(line.size * 2) / 2] += len(line.text)
                self.known |= {w.text.lower().strip(".,;:()'\"") for w in line.words}
        self.pitch = median([page.pitch for page in self.pages if page.pitch] or [0])
        del sizes[0]
        if sizes:
            self.body_size = sizes.most_common(1)[0][0]
        self.sizes = sorted((s for s in sizes if s > self.body_size * 1.12), reverse=True)

    def write(self) -> None:
        romans = [page.number for page in self.pages if page.roman]
        starts = (p.number for p in self.pages if any(BOOK_CHAPTER.match(x.text) for x in p.lines))
        begins = next((n for n in starts if n > 1 and self.is_start(n)), 1)
        front = max(max(romans, default=0), begins - 1)
        open_lines: list[Line] = []
        rows = 0
        for n, page in enumerate(self.pages):
            if _two_columns(page):
                self.draft.warn(
                    f"Page {page.number} seems to have two columns side by side. "
                    "Its words may be in the wrong order."
                )
            for item, following in self.items(page):
                if isinstance(item, Line):
                    rows = rows + 1 if item.loose and not self.listing else 0
                    if rows == 3:
                        self.draft.warn(
                            "Some rows look like a table without lines. "
                            "Their words were kept as plain text."
                        )
                    if open_lines and not self.joins(open_lines, item):
                        self.paragraph(open_lines)
                        open_lines = []
                    if not self.in_list(item, following):
                        open_lines.append(item)
                    continue
                self.paragraph(open_lines)
                open_lines, self.listing = [], False
                if isinstance(item, Grid):
                    self.table(item)
                else:
                    box, image = item
                    width = min((box[2] - box[0]) * CM_PER_POINT, 100)
                    self.draft.figure(Figure(image=image, width_cm=width, page=page.number))
            part = "front" if page.number <= front else "body"
            sideways = page.width > page.height
            after = self.pages[n + 1] if n + 1 < len(self.pages) else None
            if (
                after is None
                or (after.number <= front) != (part == "front")
                or (after.width > after.height) != sideways
            ):
                self.paragraph(open_lines)
                open_lines = []
                self.draft.end_section(part, sideways)

    def is_start(self, number: int) -> bool:
        """The page where chapter one begins, and not the contents list that names it."""
        lines = self.pages[number - 1].lines
        return sum(1 for x in lines if ENTRY.match(x.text)) < 3 and bool(
            BOOK_CHAPTER.match(lines[0].text)
        )

    def items(self, page: _Page) -> list[tuple[Item, Line | None]]:
        found: list[tuple[float, Item]] = [(line.base, line) for line in page.lines]
        found += [(grid.box[1], grid) for grid in page.grids]
        found += [(picture[0][1], picture) for picture in page.pictures]
        items = [item for _, item in sorted(found, key=lambda pair: pair[0])]
        after = [item if isinstance(item, Line) else None for item in items[1:]]
        return list(zip(items, [*after, None], strict=False))

    def in_list(self, line: Line, following: Line | None) -> bool:
        """A line of a contents list. BRAINS writes that list again."""
        if not self.listing or line.text.lower().rstrip(":. ") in TITLES:
            return False
        if ENTRY.match(line.text) or (following and ENTRY.match(following.text)):
            return True
        self.listing = False
        return False

    def joins(self, group: list[Line], line: Line) -> bool:
        """Whether this line carries on the same paragraph."""
        last, first = group[-1], group[0]
        page, before = self.pages[line.page - 1], self.pages[last.page - 1]
        if line.loose or last.loose or _marker(line.text) or CAPTION.match(line.text):
            return False
        if line.size and last.size and (abs(line.size - last.size) > 0.6 or line.bold != last.bold):
            return False
        if ENTRY.match(line.text) or ENTRY.match(last.text):
            return False
        left, right = before.column
        height = last.base - last.top
        centred = _centred(line, page) and _centred(last, before)
        room = (right - left) - (last.x1 - last.x0) if centred else right - last.x1
        if room - 0.02 * (right - left) > line.words[0].x1 - line.words[0].x0 + 0.3 * height:
            return False  # The next word would have fitted, so the writer began a new paragraph.
        if last.page != line.page:
            carries_on = line.text[0].islower() or not END.search(last.text)
            return (
                carries_on and line.page == last.page + 1 and typed_level(last.text, True) is None
            )
        usual = page.pitch or self.pitch or 1.5 * height
        more = 2.5 if END.search(last.text) else 0.3 * usual
        if line.base - last.base > max(usual + more, 1.2 * height):
            return False
        moved = line.x0 - last.x0
        return centred or len(group) == 1 or abs(moved) < 5 or first.x0 == last.x0 == line.x0

    def runs(self, lines: list[Line]) -> list[Run]:
        runs: list[Run] = []
        for n, line in enumerate(lines):
            for at, (gap, word) in enumerate(zip(line.gaps, line.words, strict=True)):
                if at == 0 and n:
                    gap = self.mend(runs, word.text)
                if gap and runs:
                    runs[-1].text += gap
                run = Run(
                    text=word.text,
                    bold=word.bold,
                    italic=word.italic,
                    raised=word.raised,
                    lowered=word.lowered,
                    unsure=word.unsure,
                )
                add_run(runs, run)
        return trimmed(runs)

    def mend(self, runs: list[Run], start: str) -> str:
        """Joins a word that was cut at the end of a line, but only when that is certain."""
        last = runs[-1].text
        if last.endswith("\u00ad"):
            runs[-1].text = last[:-1]
            return ""
        if not re.search(r"\w[-\u2010]$", last) or not start[:1].islower():
            return " "
        whole = re.split(r"\s", last)[-1][:-1] + start
        if whole.lower().strip(".,;:()'\"") in self.known:
            runs[-1].text = last[:-1]
        return ""

    def paragraph(self, lines: list[Line]) -> None:
        if not lines:
            return
        runs = self.runs(lines)
        text = "".join(r.text for r in runs)
        page = self.pages[lines[0].page - 1]
        if not text:
            return
        if level := self.title(lines, text, page):
            title = re.sub(r"\s+", " ", text)
            self.draft.heading(level, title, page.number, unsure=True)
            self.listing = title.lower().rstrip(":. ") in LISTS
            return
        self.listing = False
        layout: Literal["normal", "centre", "hanging"] = "normal"
        marker = None
        if typed := _marker(text):
            marker, layout = typed.group(1), "hanging"
            runs = without_start(runs, typed.end())
        elif all(_centred(line, page) for line in lines):
            layout = "centre"
        elif len(lines) > 1 and all(5 < x.x0 - lines[0].x0 < 80 for x in lines[1:]):
            layout = "hanging"
        self.draft.paragraph(Paragraph(runs=runs, layout=layout, marker=marker, page=page.number))

    def title(self, lines: list[Line], text: str, page: _Page) -> int | None:
        if len(lines) > 4 or CAPTION.match(text):
            return None
        if any(x.loose or ENTRY.match(x.text) for x in lines):
            return None
        size, bold = lines[0].size, all(x.bold for x in lines)
        large = size > self.body_size * 1.12
        capitals = text.isupper() and len(text) > 3
        # A scan does not tell what is bold, so there a number like 2.1 is enough.
        numbered = not size and len(text) < 80 and re.match(r"\d+\.\d[\d.]*\s+[A-Z]", text)
        plain = numbered and not text.endswith(".")
        level = typed_level(text, bool(bold or large or capitals or plain))
        if level:
            self.named, self.level = True, level
            return level
        if not (bold or large) or len(text) > 120 or END.search(text) or _marker(text):
            return None
        if not self.named and page.number == 1 and any(_centred(x, page) for x in lines):
            return None  # The title page.
        if large:
            rank = next((n for n, s in enumerate(self.sizes, 1) if size >= s - 0.3), 1)
            return min(rank, 3)
        return min(self.level + 1, 4)

    def table(self, grid: Grid) -> None:
        last = self.draft.blocks[-1] if self.draft.blocks else None
        before = self.pages[grid.page - 2].grids if grid.page > 1 else []
        first_here = not any(x.base < grid.box[1] for x in self.pages[grid.page - 1].lines)
        if (
            first_here
            and isinstance(last, Table)
            and before
            and len(before[-1].edges) == len(grid.edges)
            and all(abs(a - b) < 4 for a, b in zip(before[-1].edges, grid.edges, strict=True))
        ):
            # One table that runs over the page. Its headings are often printed again.
            again = [c.text for c in grid.rows[0]] == [c.text for c in last.rows[0]]
            last.rows += grid.rows[1:] if again else grid.rows
            return
        self.draft.table(
            Table(
                rows=grid.rows,
                columns=len(grid.edges) - 1,
                header_rows=grid.header_rows,
                page=grid.page,
            )
        )


def _column(page: _Page) -> tuple[float, float] | None:
    """None if the page has too few full lines to tell."""
    long = [x for x in page.lines if not x.loose and x.x1 - x.x0 > 0.45 * page.width]
    if len(long) < 3:
        return None
    starts = Counter(round(x.x0 / 3) for x in long)
    left = min(n for n, count in starts.items() if count >= max(starts.values()) / 2) * 3
    ends = sorted(x.x1 for x in long)
    return left, ends[int((len(ends) - 1) * 0.95)]


def _two_columns(page: _Page) -> bool:
    """Ordinary lines never leave the same strip empty near the middle of the page."""
    long = [x for x in page.lines if x.x0 < 0.35 * page.width and x.x1 > 0.65 * page.width]
    for middle in (page.width * n / 100 for n in range(40, 61)):
        clear = [x for x in long if all(w.x1 < middle - 4 or w.x0 > middle + 4 for w in x.words)]
        if len(clear) >= max(12, 0.9 * len(long)):
            return True
    return False


def _marker(text: str) -> re.Match[str] | None:
    return MARKER.match(text) or BULLET.match(text)


def _centred(line: Line, page: _Page) -> bool:
    left, right = page.column
    if line.page != page.number or right - left < 0.45 * page.width:
        left, right = 0.12 * page.width, 0.88 * page.width
    near = abs((line.x0 + line.x1) / 2 - (left + right) / 2) < 0.03 * page.width
    middle = abs((line.x0 + line.x1) / 2 - page.width / 2) < 0.02 * page.width
    return (near or middle) and line.x0 > left + 12 and line.x1 < right - 12


def _roman(text: str) -> int:
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    total = 0
    for a, b in zip(text, [*text[1:], ""], strict=True):
        total += -values[a] if b and values[b] > values[a] else values[a]
    return total


def _reads_across(page: Any) -> bool:
    across = sum(1 for c in page.chars if c["matrix"][0] > abs(c["matrix"][1]))
    return across >= len(page.chars) / 2


def _words(page: Any) -> list[Word]:
    chars = cast(list[dict[str, Any]], page.chars)
    places = {(c["text"], round(c["x0"]), round(c["top"])) for c in chars}
    if len(places) < 0.8 * len(chars):  # Some programs print each letter twice to make it bold.
        page = page.dedupe_chars()
    words: list[Word] = []
    found = page.extract_words(x_tolerance_ratio=0.15, extra_attrs=["fontname", "size"])
    for w in found:
        font = str(w["fontname"])
        text = clean(re.sub(r"\(cid:\d+\)", UNKNOWN, w["text"]), font)
        if not text.strip():
            continue
        name = font.lower()
        words.append(
            Word(
                text,
                *(float(w[k]) for k in ("x0", "top", "x1", "bottom")),
                size=round(float(w["size"]), 1) or 1,
                bold=any(k in name for k in ("bold", "black", "heavy", "demi")),
                italic="italic" in name or "oblique" in name,
                unsure=UNKNOWN in text,
            )
        )
    return words


def _picture_boxes(page: Any) -> list[Box]:
    """Some programs cut one picture into strips, so pictures that touch are joined."""
    x0, top, x1, bottom = page.bbox
    boxes: list[Box] = []
    for image in page.images[:2000]:
        box = (
            max(image["x0"], x0),
            max(image["top"], top),
            min(image["x1"], x1),
            min(image["bottom"], bottom),
        )
        if box[2] - box[0] < 1 or box[3] - box[1] < 1:
            continue
        joined = True
        while joined:
            joined = False
            for other in boxes:
                if (
                    box[0] <= other[2] + 1
                    and other[0] <= box[2] + 1
                    and box[1] <= other[3] + 1
                    and other[1] <= box[3] + 1
                ):
                    boxes.remove(other)
                    box = (
                        min(box[0], other[0]),
                        min(box[1], other[1]),
                        max(box[2], other[2]),
                        max(box[3], other[3]),
                    )
                    joined = True
                    break
        boxes.append(box)
    return boxes


def _ruled(page: Any, pictures: list[Box]) -> tuple[list[list[Box]], int]:
    """The cells of each table with lines, and how many shapes belong to a drawing."""
    shapes = [*page.lines, *page.rects, *page.curves]
    if not shapes:
        return [], 0
    tables: list[Any] = page.find_tables() if len(page.edges) <= MOST_EDGES else []
    boxes = [t.bbox for t in tables if len(t.cells) > 1]
    loose = 0
    for s in shapes:
        middle, centre = (s["x0"] + s["x1"]) / 2, (s["top"] + s["bottom"]) / 2
        inside = any(
            b[0] - 3 <= middle <= b[2] + 3 and b[1] - 3 <= centre <= b[3] + 3 for b in boxes
        )
        frame = s["x1"] - s["x0"] > 0.7 * page.width and s["bottom"] - s["top"] > 0.7 * page.height
        # A flat shape is an underline or a rule, not part of a drawing.
        loose += not inside and not frame and s["bottom"] - s["top"] > 3
    cells = [[cast(Box, c) for c in t.cells] for t in tables if len(t.cells) > 1]
    return cells, loose if loose >= 6 or (page.curves and loose >= 3) else 0


def _in(word: Word, box: Box) -> bool:
    middle, centre = (word.x0 + word.x1) / 2, (word.top + word.bottom) / 2
    return box[0] <= middle <= box[2] and box[1] <= centre <= box[3]


def _within(words: list[Word], cells: list[Box]) -> list[Word]:
    box = (
        min(c[0] for c in cells),
        min(c[1] for c in cells),
        max(c[2] for c in cells),
        max(c[3] for c in cells),
    )
    return [w for w in words if _in(w, box)]


def _is_hidden(shown: Any) -> bool:
    """A scanner can put its own reading of the words, unseen, behind the picture."""
    seen = hidden = 0
    for item in shown.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_TEXT]):
        mode = pdfium_c.FPDFTextObj_GetTextRenderMode(item.raw)
        hidden += mode == pdfium_c.FPDF_TEXTRENDERMODE_INVISIBLE
        seen += mode != pdfium_c.FPDF_TEXTRENDERMODE_INVISIBLE
        if seen + hidden >= 200:
            break
    return hidden > seen


def _draw(shown: Any, dots: int, *, grey: bool) -> tuple[Image.Image, float]:
    scale = min(dots / 72, MOST_SIDE / max(shown.get_size()))
    return shown.render(scale=scale, grayscale=grey).to_pil(), scale


def read_pdf(source: Path, before_scans: Callable[[], None] = lambda: None) -> DocumentContent:
    try:
        return _Reader(source, before_scans).read()
    except (pdfium.PdfiumError, RecursionError) as error:
        raise CannotRead("broken") from error
