"""Small changes to a section's text, paragraph by paragraph. Tables and pictures stay as they are.

A suggestion never rewrites a whole section. It names a numbered paragraph and gives new words for
it, and the words that stay keep their italics, their raised numbers and their page.
"""

import re
from collections.abc import Sequence
from difflib import SequenceMatcher
from itertools import groupby
from typing import Literal

from pydantic import BaseModel, Field

from modules.documents.schemas import Contents, Paragraph, Run, SavedBlock, SavedFigure, Table

MOST_PAIRS = 1_000_000
"""Words before times words after, where they differ. Above this, the new words are plain."""
MOST_TABLE = 6000
"""Letters of one table that are shown to the AI."""


class Edit(BaseModel):
    paragraph: int = Field(ge=0)
    """Its number in the material. With insert_after, 0 is the start of the section."""
    action: Literal["replace", "insert_after", "remove"]
    text: str
    """The whole new paragraph as plain text. Empty for remove."""


def text_of(paragraph: Paragraph) -> str:
    return "".join(r.text for r in paragraph.runs)


def numbered(blocks: Sequence[SavedBlock]) -> str:
    """The text as the AI sees it. Each block has a number, so that a place can be named."""
    lines: list[str] = []
    for n, block in enumerate(blocks, 1):
        if isinstance(block, Paragraph):
            lines.append(f"[{n}] {block.marker + ' ' if block.marker else ''}{text_of(block)}")
        elif isinstance(block, Table):
            rows = "\n".join(" | ".join(c.text for c in row) for row in block.rows)
            cut = "\n(the table goes on)" if len(rows) > MOST_TABLE else ""
            lines.append(f"[{n}] (table) {block.caption or ''}\n{rows[:MOST_TABLE]}{cut}")
        elif isinstance(block, SavedFigure):
            lines.append(f"[{n}] (figure) {block.caption or ''}")
        elif isinstance(block, Contents):  # pyright: ignore[reportUnnecessaryIsInstance]
            lines.append(f"[{n}] (list of {block.of}, made by BRAINS)")
    return "\n".join(lines)


def _pieces(text: str) -> list[str]:
    return re.findall(r"\s+|\w+|[^\w\s]", text)


def _staying(before: Sequence[str], after: Sequence[str]) -> dict[int, int]:
    """For each word of `after` that was there already, its place in `before`."""
    start, end = 0, 0
    most = min(len(before), len(after))
    while start < most and before[start] == after[start]:
        start += 1
    while end < most - start and before[-1 - end] == after[-1 - end]:
        end += 1
    out = {n: n for n in range(start)}
    out |= {len(after) - n: len(before) - n for n in range(1, end + 1)}
    old, new = before[start : len(before) - end], after[start : len(after) - end]
    if len(old) * len(new) <= MOST_PAIRS:
        for a, b, size in SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks():
            out |= {start + b + n: start + a + n for n in range(size)}
    return out


def _whole_cites(styles: Sequence[Run], places: Sequence[int | None]) -> set[str]:
    """The citations whose words all stay, in one piece. A bracket of one is not a citation."""
    before: dict[str, list[int]] = {}
    for n, run in enumerate(styles):
        if run.cite:
            before.setdefault(run.cite.id, []).append(n)
    out: set[str] = set()
    for id, old in before.items():
        at = places.index(old[0]) if old[0] in places else -1
        if at >= 0 and list(places[at : at + len(old)]) == old:
            out.add(id)
    return out


def reword(old: Paragraph, text: str) -> Paragraph:
    """New words in an old paragraph. What stays the same keeps its bold, italics and so on."""
    styles = [run for run in old.runs for _ in run.text]
    before, after = _pieces(text_of(old)), _pieces(text)
    starts: list[int] = []
    at = 0
    for piece in before:
        starts.append(at)
        at += len(piece)
    plain = Run(text="")
    stays = _staying(before, after)
    letters: list[tuple[str, Run]] = []
    places: list[int | None] = []
    """Where each letter stood before."""
    for n, piece in enumerate(after):
        for k, letter in enumerate(piece):
            place = starts[stays[n]] + k if n in stays else None
            places.append(place)
            letters.append((letter, plain if place is None else styles[place]))
    whole = _whole_cites(styles, places)

    def look(pair: tuple[str, Run]) -> dict[str, object]:
        kept: dict[str, object] = pair[1].model_dump(exclude={"text", "unsure"})
        if pair[1].cite and pair[1].cite.id not in whole:
            kept["cite"] = None
        return kept

    runs = [
        Run.model_validate({**style, "text": "".join(letter for letter, _ in some)})
        for style, some in groupby(letters, key=look)
    ]
    return old.model_copy(update={"runs": runs})


def apply_edits(blocks: Sequence[SavedBlock], edits: Sequence[Edit]) -> list[SavedBlock]:
    """Raises ValueError, with a reason for the AI, if an edit does not fit this section."""
    out: list[list[SavedBlock]] = [[], *([b] for b in blocks)]
    used: set[int] = set()
    for edit in edits:
        n, text = edit.paragraph, " ".join(edit.text.split())
        if n >= len(out) or (n == 0 and edit.action != "insert_after"):
            raise ValueError(f"There is no paragraph {n} in this section")
        if edit.action != "remove" and not text:
            raise ValueError(f"The new text for paragraph {n} is empty")
        here = blocks[n - 1] if n else None
        if edit.action == "insert_after":
            near = here if isinstance(here, Paragraph) and not here.marker else None
            layout = near.layout if near else "normal"
            out[n].append(Paragraph(runs=[Run(text=text)], layout=layout))
            continue
        if not isinstance(here, Paragraph):
            raise ValueError(f"[{n}] is not a paragraph, so it cannot be changed")
        if n in used:
            raise ValueError(f"Paragraph {n} is changed twice")
        used.add(n)
        out[n][:1] = [] if edit.action == "remove" else [_reworded(here, text)]
    return [block for some in out for block in some]


def _reworded(here: Paragraph, text: str) -> Paragraph:
    if here.marker and text.startswith(f"{here.marker} "):  # The number is kept apart.
        text = text[len(here.marker) + 1 :]
    return reword(here, text)
