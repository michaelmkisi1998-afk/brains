"""How pasted comments are taken apart and compared. No AI is needed for either."""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher

START = re.compile(r"^\s*(?:\(?\d{1,3}[.)\]:]|\(?[a-zA-Z][.)]|[-•*▪●])\s+")
SMALL = {
    *("the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "are", "be", "this", "that"),
    *("it", "your", "you", "please", "should", "with", "for", "as", "more", "not", "do"),
}
ALIKE = 0.6
MOST_COMPARED = 2000
"""Letters of a comment that are compared with older ones."""
MOST_PAIRS = 250_000
"""Paragraphs before times paragraphs after. Above this, their order is not looked at."""


def separate(text: str) -> list[str]:
    """A numbered or dotted line begins a comment. Without any, each line is one, unless empty
    lines already stand between them."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    marked = any(START.match(line) for line in lines)
    empty = [not line.strip() for line in lines]
    filled = [n for n, nothing in enumerate(empty) if not nothing]
    apart = bool(filled) and any(empty[filled[0] : filled[-1]])
    out: list[list[str]] = [[]]
    for line in lines:
        if not line.strip():
            if not marked:
                out.append([])
            continue
        if START.match(line) or (not marked and not apart):
            out.append([])
        out[-1].append(START.sub("", line, count=1).strip())
    return [" ".join(some) for some in out if any(some)]


def words_of(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text[:MOST_COMPARED].lower()) if w not in SMALL}


def alike(comment: str, others: Mapping[int, set[str]]) -> int | None:
    """The number of the comment that is most like this one, if any is close enough. `others` has
    the words of each."""
    mine = words_of(comment)
    best, found = 0.0, None
    for number, theirs in others.items():
        if not theirs or min(len(mine), len(theirs)) < ALIKE * max(len(mine), len(theirs)):
            continue  # Even if one were inside the other, they would not be alike enough.
        both = len(mine & theirs)
        same = both / (len(mine) + len(theirs) - both)
        if same > best:
            best, found = same, number
    return found if best >= ALIKE else None


def difference(before: Sequence[str], after: Sequence[str]) -> tuple[list[str], list[str]]:
    """Only the paragraphs that are not the same."""
    start, end = 0, 0
    for one, other in zip(before, after, strict=False):
        if one != other:
            break
        start += 1
    for one, other in zip(reversed(before[start:]), reversed(after[start:]), strict=False):
        if one != other:
            break
        end += 1
    before, after = before[start : len(before) - end], after[start : len(after) - end]
    if len(before) * len(after) > MOST_PAIRS:
        return _only_in(before, after), _only_in(after, before)
    gone: list[str] = []
    new: list[str] = []
    for tag, a, b, c, d in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag != "equal":
            gone += [p for p in before[a:b] if p.strip()]
            new += [p for p in after[c:d] if p.strip()]
    return gone, new


def _only_in(some: Sequence[str], others: Sequence[str]) -> list[str]:
    left = Counter(others)
    out: list[str] = []
    for paragraph in some:
        if left[paragraph]:
            left[paragraph] -= 1
        elif paragraph.strip():
            out.append(paragraph)
    return out
