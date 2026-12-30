"""Where a text cites its sources, and the sentence that each citation stands behind."""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from modules.documents.schemas import Cite, Paragraph, SavedBlock

_MARK = re.compile("\ue000(\\d+)\ue001")
_AFTER = re.compile("([.!?])((?:\ue000\\d+\ue001)+)")
"""A number that is written straight behind the full stop belongs to the sentence before it."""
_END = re.compile(
    r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\bal\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bvs\.)(?<!\bcf\.)"
    r"(?<!\bNo\.)(?<!\bDr\.)\s+(?=[\"'(\u201c\u2018]?[A-Z0-9\ue000])"
)


@dataclass(frozen=True)
class Place:
    cite: Cite
    claim: str
    """The words that lean on the source, without the citation itself."""


def places(blocks: Sequence[SavedBlock]) -> Iterator[Place]:
    for block in blocks:
        if isinstance(block, Paragraph):
            yield from _in_paragraph(block)


def _in_paragraph(block: Paragraph) -> Iterator[Place]:
    cites: list[Cite] = []
    text = ""
    for run in block.runs:
        if run.cite is None:
            text += re.sub("[\ue000\ue001]", "", run.text)
        elif cites and cites[-1] == run.cite and text.endswith(f"{len(cites) - 1}\ue001"):
            continue  # One citation in several runs, because part of it is in italics.
        else:
            text += f"\ue000{len(cites)}\ue001"
            cites.append(run.cite)
    text = _AFTER.sub(r"\2\1", text)
    sentences = _END.split(text)
    for n, sentence in enumerate(sentences):
        for found in _MARK.finditer(sentence):
            claim = _plain(sentence)
            if len(claim.split()) < 3 and n:  # It stands after the full stop.
                claim = _plain(sentences[n - 1])
            yield Place(cites[int(found[1])], claim)


def _plain(sentence: str) -> str:
    text = re.sub(r"\s+", " ", _MARK.sub("", sentence)).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", text)
