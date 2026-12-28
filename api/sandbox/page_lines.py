"""Turns the loose words on a page into lines and rows. Used for PDF text and for scans."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property

from modules.documents.schemas import MOST_COLUMNS, Cell
from sandbox.draft import MARKER

Box = tuple[float, float, float, float]
"""Left, top, right, bottom, in points from the top left corner."""
CELL_EDGE = 4
FIRST_NUMBER = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})*\.?|[\u2022\u25cf\u25aa\u25a0\u27a2\u2013-])$")


@dataclass(slots=True)
class Word:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float
    size: float = 0
    """0 when it came from a picture, because then nobody knows."""
    bold: bool = False
    italic: bool = False
    unsure: bool = False
    raised: bool = False
    lowered: bool = False


@dataclass
class Line:
    words: list[Word]
    page: int

    @cached_property
    def x0(self) -> float:
        return self.words[0].x0

    @cached_property
    def x1(self) -> float:
        return max(w.x1 for w in self.words)

    @cached_property
    def top(self) -> float:
        return min(w.top for w in self.words)

    @cached_property
    def base(self) -> float:
        bottoms = sorted(w.bottom for w in self.words)
        return bottoms[len(bottoms) // 2]

    @cached_property
    def size(self) -> float:
        sizes = Counter[float]()
        for w in self.words:
            sizes[w.size] += len(w.text)
        return sizes.most_common(1)[0][0]

    @cached_property
    def bold(self) -> bool:
        return all(w.bold for w in self.words)

    @cached_property
    def gaps(self) -> list[str]:
        """What stands before each word: nothing, a space, or a tab for a wide gap."""
        found = [""]
        for n, (last, word) in enumerate(zip(self.words, self.words[1:], strict=False), 1):
            gap, height = word.x0 - last.x1, max(self.size, last.bottom - last.top)
            after_number = n == 1 and (
                FIRST_NUMBER.match(last.text) or MARKER.match(last.text + " ")
            )
            if gap > 2.5 * height and not after_number:
                found.append("\t")
            else:
                found.append(" " if not word.size or gap > 0.15 * word.size else "")
        return found

    @cached_property
    def text(self) -> str:
        return "".join(g + w.text for g, w in zip(self.gaps, self.words, strict=True))

    @property
    def loose(self) -> bool:
        return "\t" in self.gaps


def lines_of(words: Iterable[Word], page: int) -> list[Line]:
    rows: list[list[Word]] = []
    for word in sorted(words, key=lambda w: ((w.top + w.bottom) / 2, w.x0)):
        middle = (word.top + word.bottom) / 2
        for row in rows[-3:]:  # A raised letter may come before the line that it belongs to.
            big = max(row, key=lambda w: w.bottom - w.top)
            low, high = max(big.top, word.top), min(big.bottom, word.bottom)
            if big.top <= middle <= big.bottom and (high - low) > 0.5 * (word.bottom - word.top):
                row.append(word)
                break
        else:
            rows.append([word])
    lines = [Line(sorted(row, key=lambda w: w.x0), page) for row in rows]
    for line in lines:
        for w in line.words:
            if w.size and w.size < 0.8 * line.size:
                w.raised = w.bottom < line.base - 0.1 * line.size
                w.lowered = not w.raised and w.bottom > line.base + 0.02 * line.size
    return sorted(lines, key=lambda line: line.base)


@dataclass
class Grid:
    """A table with ruled lines, as the PDF draws it."""

    box: Box
    rows: list[list[Cell]]
    edges: list[float]
    page: int
    header_rows: int


def _steps(values: Iterable[float]) -> list[float]:
    found: list[float] = []
    for v in sorted(values):
        if not found or v - found[-1] > CELL_EDGE:
            found.append(v)
    return found


def _at(steps: list[float], v: float) -> int:
    return min(range(len(steps)), key=lambda n: abs(steps[n] - v))


def grid_of(cells: list[Box], words: list[Word], page: int) -> Grid | None:
    """None if this is a frame or a rule, not a table."""
    xs = _steps(x for c in cells for x in (c[0], c[2]))
    ys = _steps(y for c in cells for y in (c[1], c[3]))
    wide, high = len(xs) - 1, len(ys) - 1
    if not (2 <= wide <= MOST_COLUMNS and 1 <= high <= 2000 and wide * high <= 20_000):
        return None
    owner: dict[tuple[int, int], tuple[int, int]] = {}
    sizes: dict[tuple[int, int], tuple[int, int]] = {}
    for x0, top, x1, bottom in sorted(cells, key=lambda c: (c[1], c[0])):
        x, y, across, down = _at(xs, x0), _at(ys, top), _at(xs, x1), _at(ys, bottom)
        places = [(j, i) for j in range(y, down) for i in range(x, across)]
        if places and not any(p in owner for p in places):
            owner |= dict.fromkeys(places, (y, x))
            sizes[y, x] = (across - x, down - y)
    inside: dict[tuple[int, int], list[Word]] = {}
    for w in words:
        middle, centre = (w.x0 + w.x1) / 2, (w.top + w.bottom) / 2
        x = sum(1 for e in xs[1:-1] if middle > e)
        y = sum(1 for e in ys[1:-1] if centre > e)
        inside.setdefault(owner.get((y, x), (y, x)), []).append(w)
    rows: list[list[Cell]] = []
    for y in range(high):
        row: list[Cell] = []
        for x in range(wide):
            if owner.get((y, x), (y, x)) == (y, x):
                across, down = sizes.get((y, x), (1, 1))
                own = inside.get((y, x), [])
                text = " ".join(line.text.replace("\t", " ") for line in lines_of(own, page))
                unsure = any(w.unsure for w in own)
                row.append(Cell(text=text, across=across, down=down, unsure=unsure))
        rows.append(row)
    if not any(c.text for row in rows for c in row):
        return None
    spans = max((c.down for c in rows[0]), default=1)
    return Grid((xs[0], ys[0], xs[-1], ys[-1]), rows, xs, page, min(spans, high))
