"""How pasted comments are taken apart and compared. No AI is needed for either."""

import re
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher

START = re.compile(r"^\s*(?:\(?\d{1,3}[.)\]:]|\(?[a-zA-Z][.)]|[-•*▪●])\s+")
SMALL = {
    *("the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "are", "be", "this", "that"),
    *("it", "your", "you", "please", "should", "with", "for", "as", "more", "not", "do"),
}
ALIKE = 0.6


def separate(text: str) -> list[str]:
    """A numbered or dotted line begins a comment. Without any, each line is one, unless empty
    lines already stand between them."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    marked = any(START.match(line) for line in lines)
    apart = bool(re.search(r"\S[^\S\n]*\n\s*\n\s*\S", text))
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


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if w not in SMALL}


def alike(comment: str, others: Mapping[int, str]) -> int | None:
    """The number of the comment that is most like this one, if any is close enough."""
    mine = _words(comment)
    best, found = 0.0, None
    for number, other in others.items():
        theirs = _words(other)
        if not mine or not theirs:
            continue
        same = len(mine & theirs) / len(mine | theirs)
        if same > best:
            best, found = same, number
    return found if best >= ALIKE else None


def difference(before: Sequence[str], after: Sequence[str]) -> tuple[list[str], list[str]]:
    """Only the paragraphs that are not the same."""
    gone: list[str] = []
    new: list[str] = []
    for tag, a, b, c, d in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag != "equal":
            gone += [p for p in before[a:b] if p.strip()]
            new += [p for p in after[c:d] if p.strip()]
    return gone, new
