"""Works out the numbers that Word shows but never writes down, such as "1.2" before a heading."""

import re
from dataclasses import dataclass
from typing import Any

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LEVELS = 9
WORDS = (
    *("One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"),
    *("Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen"),
    *("Eighteen", "Nineteen", "Twenty"),
)
ROMAN = (
    *((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l")),
    *((40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")),
)


def value(node: Any, tag: str) -> str | None:
    """The w:val of a child, or None."""
    child = node.find(W + tag) if node is not None else None
    return None if child is None else child.get(W + "val")


def number(text: str | None, otherwise: int | None = None) -> int | None:
    return int(text) if text and re.fullmatch(r"-?\d{1,9}", text) else otherwise


def shown(count: int, form: str) -> str | None:
    """None if this kind of number is not one that BRAINS knows."""
    if form == "none":
        return ""
    if form == "decimal":
        return str(count)
    if form == "decimalZero":
        return f"{count:02}"
    if not 0 < count < 4000:
        return None
    if form in ("lowerLetter", "upperLetter"):
        letters = chr(97 + (count - 1) % 26) * ((count - 1) // 26 + 1)
        return letters if form == "lowerLetter" else letters.upper()
    if form in ("lowerRoman", "upperRoman"):
        letters = ""
        for size, letter in ROMAN:
            letters += letter * (count // size)
            count %= size
        return letters if form == "lowerRoman" else letters.upper()
    if form == "cardinalText" and count <= len(WORDS):
        return WORDS[count - 1]
    return None


@dataclass
class Level:
    start: int
    form: str
    text: str
    restart: int | None
    legal: bool
    capitals: bool


def _level(node: Any) -> Level:
    form = next(node.iter(W + "numFmt"), None)  # Word wraps the unusual ones in a choice.
    return Level(
        start=number(value(node, "start"), 0) or 0,
        form="decimal" if form is None else form.get(W + "val") or "",
        text=value(node, "lvlText") or "",
        restart=number(value(node, "lvlRestart")),
        legal=node.find(W + "isLgl") is not None,
        capitals=node.find(f"{W}rPr/{W}caps") is not None,
    )


def _levels(node: Any) -> dict[int, Level]:
    found = {number(e.get(W + "ilvl"), 0) or 0: _level(e) for e in node.findall(W + "lvl")}
    return {n: level for n, level in found.items() if 0 <= n < LEVELS}


class Numbering:
    def __init__(self, root: Any | None) -> None:
        self._abstract: dict[str, Any] = {}
        self._by_style: dict[str, str] = {}
        self._lists: dict[str, Any] = {}
        self._ready: dict[str, tuple[str, dict[int, Level], dict[int, int]] | None] = {}
        self._counts: dict[str, list[int | None]] = {}
        self._begun: set[tuple[str, int]] = set()
        if root is None:
            return
        for node in root.findall(W + "abstractNum"):
            key = node.get(W + "abstractNumId") or ""
            self._abstract[key] = node
            if style := value(node, "styleLink"):
                self._by_style[style] = key
        self._lists = {n.get(W + "numId") or "": n for n in root.findall(W + "num")}

    def _find(self, list_id: str) -> tuple[str, dict[int, Level], dict[int, int]] | None:
        node = self._lists.get(list_id)
        key = value(node, "abstractNumId") or ""
        if link := value(self._abstract.get(key), "numStyleLink"):
            key = self._by_style.get(link, "")
        if node is None or key not in self._abstract:
            return None
        levels, starts = _levels(self._abstract[key]), dict[int, int]()
        for change in node.findall(W + "lvlOverride"):
            at = number(change.get(W + "ilvl"), 0) or 0
            levels |= {n: v for n, v in _levels(change).items() if n == at}
            start = number(value(change, "startOverride"))
            if start is not None:
                starts[at] = start
        return key, levels, starts

    def next(self, list_id: str, at: int) -> str | None:
        """The mark for the next item, or None if it cannot be known for certain."""
        if list_id not in self._ready:
            self._ready[list_id] = self._find(list_id)
        found = self._ready[list_id]
        if found is None or at not in found[1]:
            return None
        key, levels, starts = found
        level = levels[at]
        counts = self._counts.setdefault(key, [None] * LEVELS)
        last = counts[at]
        if at in starts and (list_id, at) not in self._begun:
            self._begun.add((list_id, at))
            counts[at] = starts[at]
        else:
            counts[at] = level.start if last is None else last + 1
        for deeper in range(at + 1, LEVELS):
            restart = levels[deeper].restart if deeper in levels else None
            # 0 means never. Any other number means only after that level or a higher one.
            if restart is None or at < restart:
                counts[deeper] = None
        if level.form == "bullet":
            return "\u2022"
        return self._write(level, levels, counts)

    def _write(
        self, level: Level, levels: dict[int, Level], counts: list[int | None]
    ) -> str | None:
        out = ""
        for piece in re.split(r"(%[1-9])", level.text):
            if not re.fullmatch(r"%[1-9]", piece):
                out += piece
                continue
            n = int(piece[1]) - 1
            count = counts[n]
            if count is None or n not in levels:
                return None
            form = levels[n].form
            text = shown(count, "decimal" if level.legal and form != "none" else form)
            if text is None:
                return None
            out += text
        return (out.upper() if level.capitals else out).strip()
