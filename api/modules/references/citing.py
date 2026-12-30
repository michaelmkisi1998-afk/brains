"""Turns the citations in a text, and its reference list, into the style of the university.

A citation holds which source is meant, not only its words. So the numbers of Vancouver, the a and b
of APA and the list itself are always worked out again from the whole document."""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import groupby
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.documents.schemas import Cite, Contents, Paragraph, Run, SavedBlock
from modules.references.models import Reference
from modules.references.schemas import Details
from modules.references.styles import Cited, Style, in_text, reference_list

APPENDIX = re.compile(r"^\W*(\d+\W+)*(appendix|appendices|annex|annexes|viambatisho)\b", re.I)
LIST = re.compile(r"^[\W\d]*(list of )?(references|bibliography|works cited|marejeo)\W*$", re.I)
Saved = tuple[str, int, str, list[SavedBlock]]
"""The heading, its level, the part of the document, and the text of one section."""


def library(db: Session, project: UUID) -> dict[UUID, Details]:
    """Also the sources that were taken out, because an older text may still cite them."""
    rows = db.scalars(select(Reference).where(Reference.project_id == project))
    return {r.id: Details.model_validate(r.csl) for r in rows}


def cites(blocks: Sequence[SavedBlock]) -> Iterator[Cite]:
    for block in blocks:
        if isinstance(block, Paragraph):
            for cite, _ in groupby(block.runs, key=lambda r: r.cite):
                if cite:
                    yield cite


def as_runs(
    style: Style, known: dict[UUID, Details], order: Sequence[UUID], cite: Cite
) -> list[Run]:
    """How one citation looks. `order` has every source of the document as the text cites them.
    Nothing if none of its sources is known."""
    wanted = [
        Cited(key=str(s.reference_id), locator=s.locator)
        for s in cite.sources
        if s.reference_id in known
    ]
    if not wanted:
        return []
    books = {str(id): details for id, details in known.items()}
    new = in_text(style, books, [str(id) for id in order], wanted, cite.narrative)
    return [run.model_copy(update={"cite": cite}) for run in new]


@dataclass(frozen=True)
class Styled:
    sections: list[Saved]
    listed: int
    """How many sources the list has."""


def styled(style: Style, known: dict[UUID, Details], sections: Sequence[Saved]) -> Styled:
    order = [
        s.reference_id
        for *_, blocks in sections
        for cite in cites(blocks)
        for s in cite.sources
        if s.reference_id in known
    ]

    def cited(cite: Cite, old: list[Run]) -> list[Run]:
        new = as_runs(style, known, order, cite)
        return new or [run.model_copy(update={"cite": None}) for run in old]

    books = {str(id): details for id, details in known.items()}
    entries = reference_list(style, books, [str(id) for id in order]) if order else []
    lines = [
        Paragraph(
            runs=entry.runs,
            layout="hanging",
            marker=f"{entry.number}." if entry.number else None,
        )
        for entry in entries
    ]
    out: list[Saved] = []
    placed = False
    for heading, level, part, blocks in sections:
        here: list[SavedBlock] = []
        for block in blocks:
            if isinstance(block, Contents) and block.of == "references":
                here += [] if placed else lines
                placed = True
            elif isinstance(block, Paragraph):
                runs: list[Run] = []
                for cite, group in groupby(block.runs, key=lambda r: r.cite):
                    old = list(group)
                    runs += cited(cite, old) if cite else old
                here.append(block.model_copy(update={"runs": runs}))
            else:
                here.append(block)
        out.append((heading, level, part, here))
    if lines and not placed:
        # Nobody may export a text whose sources are listed nowhere.
        own = next((s for s in out if LIST.match(s[0])), None)
        if own:
            own[3].extend(lines)  # Below what the researcher has listed by hand.
        else:
            at = next((n for n, s in enumerate(out) if APPENDIX.match(s[0])), len(out))
            out.insert(at, ("References", 1, "body", list(lines)))
    return Styled(out, len(entries))
