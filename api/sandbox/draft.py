"""What the Word reader and the PDF reader share: the blocks found so far, and how titles look."""

import re
from collections import Counter
from typing import Literal

from modules.documents.schemas import (
    MOST_CELLS,
    MOST_COLUMNS,
    Block,
    Contents,
    DocumentContent,
    Figure,
    Heading,
    Lost,
    Paragraph,
    Run,
    Section,
    Table,
)

MOST_PAGES = 200
MOST_BLOCKS = 50_000

Cannot = Literal["broken", "too_big", "too_slow", "too_many_pages", "empty"]


class CannotRead(Exception):
    """This file will never be read, so trying again would not help."""

    def __init__(self, reason: Cannot) -> None:
        super().__init__(reason)
        self.reason: Cannot = reason


LISTS: dict[str, Literal["headings", "tables", "figures"]] = {
    "table of contents": "headings",
    "table of content": "headings",
    "contents": "headings",
    "yaliyomo": "headings",
    "list of tables": "tables",
    "list of table": "tables",
    "orodha ya majedwali": "tables",
    "list of figures": "figures",
    "list of figure": "figures",
    "orodha ya vielelezo": "figures",
}
TITLES = {
    *LISTS,
    *("abstract", "ikisiri", "certification", "declaration", "declaration and copyright"),
    *("copyright", "dedication", "acknowledgement", "acknowledgements", "acknowledgment"),
    *("acknowledgments", "shukrani", "list of abbreviations", "list of acronyms"),
    *("abbreviations", "abbreviations and acronyms", "list of abbreviations and acronyms"),
    *("list of appendices", "definition of terms", "definitions of key terms"),
    *("operational definitions", "executive summary", "introduction", "utangulizi"),
    *("literature review", "methodology", "research methodology", "materials and methods"),
    *("methods", "results", "findings", "discussion", "results and discussion", "conclusion"),
    *("conclusions", "recommendations", "conclusion and recommendations"),
    *("conclusions and recommendations", "references", "marejeo", "bibliography"),
    *("appendix", "appendices", "viambatisho", "budget", "work plan"),
}
CHAPTER = re.compile(r"^(?:chapter|sura ya|appendix|annex|kiambatisho)\s+\w+", re.I)
NUMBERED = re.compile(r"^(\d{1,2}(?:\.\d{1,2})*)\.?\s+[^\W\d]")
CAPTION = re.compile(r"^(Table|Figure|Fig\.?)\s+(\d+(?:[.\-]\d+)*[a-z]?)\s*([:.])\s*(\S.*)$", re.I)
CAPTION_NO_COLON = re.compile(
    r"^(Table|Figure|Fig\.?)\s+(\d+(?:[.\-]\d+)*[a-z]?)()\s+([^\Wa-z\d].*)$", re.I
)
ROMAN = r"(?=[ivx])x{0,3}(?:ix|iv|v?i{0,3})"
MARKER = re.compile(rf"^(\((?:{ROMAN}|\d{{1,3}}|[a-z])\)|(?:{ROMAN}|\d{{1,3}}|[a-z])[.)])\s+", re.I)
BULLET = re.compile(r"^([\u2022\u25cf\u25cb\u25aa\u25a0\u2013\u2014\u2713\u27a2*-])\s+")

# Word's old Symbol font keeps its letters in a private place that no other font understands.
SYMBOL = dict(
    zip(
        range(0xF061, 0xF07B),
        "\u03b1\u03b2\u03c7\u03b4\u03b5\u03c6\u03b3\u03b7\u03b9\u03d5\u03ba\u03bb\u03bc"
        "\u03bd\u03bf\u03c0\u03b8\u03c1\u03c3\u03c4\u03c5\u03d6\u03c9\u03be\u03c8\u03b6",
        strict=True,
    )
) | {
    **{0xF044: "\u0394", 0xF046: "\u03a6", 0xF053: "\u03a3", 0xF057: "\u03a9"},
    **{0xF0A3: "\u2264", 0xF0B3: "\u2265", 0xF0B1: "\u00b1", 0xF0B4: "\u00d7", 0xF0B8: "\u00f7"},
    **{0xF0B9: "\u2260", 0xF0BB: "\u2248", 0xF0D6: "\u221a", 0xF0E5: "\u2211", 0xF0A5: "\u221e"},
    **{0xF0B0: "\u00b0", 0xF0B7: "\u2022"},
    **{0xF0AE: "\u2192", 0xF0AC: "\u2190", 0xF0DE: "\u21d2"},
    **{n: chr(n - 0xF000) for n in range(0xF020, 0xF040)},
}
WINGDINGS = {
    **{0xF06C: "\u25cf", 0xF06E: "\u25a0", 0xF06F: "\u25a1", 0xF071: "\u2751", 0xF076: "\u2756"},
    **{0xF0A7: "\u25aa", 0xF0A8: "\u25a1", 0xF0B7: "\u2022", 0xF0D8: "\u27a2", 0xF0E0: "\u2192"},
    **{0xF0FB: "\u2717", 0xF0FC: "\u2713", 0xF0FD: "\u2612", 0xF0FE: "\u2611", 0xF020: " "},
}
UNKNOWN = "\ufffd"
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]")


def clean(text: str, font: str = "") -> str:
    """Known symbols become normal letters, and unknown ones a mark that shows the gap."""
    if text.isascii():
        return CONTROL.sub("", text)
    text = text.translate(WINGDINGS if "wingdings" in font.lower() else SYMBOL)
    return CONTROL.sub("", re.sub("[\ue000-\uf8ff]", UNKNOWN, text))


def typed_level(text: str, strong: bool) -> int | None:
    """The level of a title that has no heading style. `strong` means bold, large or capitals."""
    if len(text) > 150 or not strong or text.endswith((",", ";")):
        return None
    if text.lower().rstrip(":. ") in TITLES or (CHAPTER.match(text) and not text.endswith(".")):
        return 1
    if found := NUMBERED.match(text):
        return min(found.group(1).count(".") + 1, 6)
    return None


def add_run(runs: list[Run], run: Run) -> None:
    if not run.text:
        return
    if runs and runs[-1].model_copy(update={"text": run.text}) == run:
        runs[-1].text += run.text
    else:
        runs.append(run)


def without_start(runs: list[Run], length: int) -> list[Run]:
    kept: list[Run] = []
    for run in runs:
        if length < len(run.text):
            kept.append(run.model_copy(update={"text": run.text[length:]}))
        length = max(0, length - len(run.text))
    return kept


def trimmed(runs: list[Run]) -> list[Run]:
    text = "".join(r.text for r in runs)
    kept = without_start(runs, len(text) - len(text.lstrip()))
    while kept and not kept[-1].text.rstrip():
        kept.pop()
    if kept:
        kept[-1] = kept[-1].model_copy(update={"text": kept[-1].text.rstrip()})
    return kept


class Draft:
    def __init__(self) -> None:
        self.sections: list[Section] = []
        self.blocks: list[Block] = []
        self.lost: Counter[Lost] = Counter()
        self.warnings: list[str] = []
        self.guessed = 0
        self.symbols = 0
        self._cells = 0
        self._count = 0
        self._waiting: tuple[str, str, str, Paragraph] | None = None
        self._numbers: Counter[str] = Counter()
        self._renumbered = False

    def warn(self, text: str) -> None:
        if text not in self.warnings:
            self.warnings.append(text)

    def _add(self, block: Block) -> None:
        self._flush()
        self._count += 1
        if self._count > MOST_BLOCKS:
            raise CannotRead("too_big")
        self.blocks.append(block)

    def _flush(self) -> None:
        """A title that no table or picture followed is ordinary text."""
        if self._waiting:
            paragraph, self._waiting = self._waiting[3], None
            self._add(paragraph)

    def _caption(self, kind: Literal["Table", "Figure"], number: str, words: str) -> str:
        self._numbers[kind] += 1
        self._renumbered |= number != str(self._numbers[kind])
        return words

    def heading(self, level: int, text: str, page: int | None, *, unsure: bool = False) -> None:
        self.guessed += unsure
        self._add(Heading(level=min(level, 6), text=text, page=page, unsure=unsure))
        if of := LISTS.get(text.lower().rstrip(":. ")):
            self.contents(of, page)

    def contents(self, of: Literal["headings", "tables", "figures"], page: int | None) -> None:
        last = self.blocks[-1] if self.blocks else None
        if not (isinstance(last, Contents) and last.of == of):
            self._add(Contents(of=of, page=page))

    def paragraph(self, paragraph: Paragraph, *, is_caption: bool = False) -> None:
        text = "".join(r.text for r in paragraph.runs).strip()
        found = CAPTION.match(text) or CAPTION_NO_COLON.match(text)
        # "Table 2 shows ..." is a sentence, unless Word says that it is a caption.
        if found and not found.group(3) and found.group(4)[0].islower() and not is_caption:
            found = None
        if not found or len(text) > 400:
            self._add(paragraph)
            return
        kind, number, words = found.group(1)[0].upper(), found.group(2), found.group(4)
        last = self.blocks[-1] if self.blocks and not self._waiting else None
        if kind == "F" and isinstance(last, Figure) and last.caption is None:
            last.caption = self._caption("Figure", number, words)
            return
        self._flush()
        self._waiting = (kind, number, words, paragraph)

    def table(self, table: Table) -> None:
        self._cells += len(table.rows) * table.columns
        if self._cells > MOST_CELLS or table.columns > MOST_COLUMNS:
            raise CannotRead("too_big")
        if self._waiting and self._waiting[0] == "T":
            _, number, words, _ = self._waiting
            table.caption, self._waiting = self._caption("Table", number, words), None
        self._add(table)

    def figure(self, figure: Figure) -> None:
        if self._waiting and self._waiting[0] == "F":
            _, number, words, _ = self._waiting
            figure.caption, self._waiting = self._caption("Figure", number, words), None
        self._add(figure)

    def end_section(self, part: Literal["front", "body"], sideways: bool) -> None:
        self._flush()
        if self.blocks:
            last = self.sections[-1] if self.sections else None
            if last and (last.part, last.sideways) == (part, sideways) and len(self.sections) > 900:
                last.blocks += self.blocks
            else:
                self.sections.append(Section(part=part, sideways=sideways, blocks=self.blocks))
            self.blocks = []
        if len(self.sections) > 1000:
            raise CannotRead("too_big")

    def finish(self, pages: int | None, *, used_ocr: bool = False) -> DocumentContent:
        if not self.sections:
            raise CannotRead("empty")
        if self.guessed:
            count = "1 heading was" if self.guessed == 1 else f"{self.guessed} headings were"
            self.warn(f"{count} found by how the words look, not by a heading style. Check each.")
        if self._renumbered:
            self.warn(
                "Tables and figures are numbered again: 1, 2, 3. "
                "Check each place in the text that names one by its number."
            )
        if self.symbols:
            self.warn(f"Some special symbols could not be read. Each is shown as {UNKNOWN}.")
        return DocumentContent(
            sections=self.sections,
            warnings=self.warnings,
            lost=dict(self.lost),
            pages=pages,
            used_ocr=used_ocr,
        )
