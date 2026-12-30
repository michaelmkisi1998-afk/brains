"""What both citation styles need to put a line together."""

import re

from modules.documents.schemas import Run
from modules.references.schemas import Details

MONTHS = (
    *("January", "February", "March", "April", "May", "June", "July", "August", "September"),
    *("October", "November", "December"),
)


class Line:
    """Text in runs, as documents keep it. Neighbours that look the same become one run."""

    def __init__(self) -> None:
        self.runs: list[Run] = []

    def add(self, text: str, italic: bool = False) -> "Line":
        if not text:
            return self
        if self.runs and self.runs[-1].italic == italic:
            self.runs[-1] = Run(text=self.runs[-1].text + text, italic=italic)
        else:
            self.runs.append(Run(text=text, italic=italic))
        return self

    def stop(self) -> "Line":
        """A full stop, unless the text already ends with one or with another end."""
        end = self.runs[-1].text[-1:] if self.runs else ""
        return self if end in (".", "?", "!", "") else self.add(".")

    def part(self, text: str) -> "Line":
        """A part of its own, with its full stop. Nothing if there is no text."""
        return self.space().add(text).stop() if text else self

    def space(self) -> "Line":
        return self.add(" ") if self.runs else self


def initials(given: str) -> list[str]:
    """Juma Kassim, J. K. and JK are all J and K. The second of Jean-Luc keeps its hyphen."""
    out: list[str] = []
    for word in re.split(r"[\s.]+", given):
        if word.isupper() and 1 < len(word) <= 3:  # As medical suppliers write them.
            out += word
            continue
        for i, piece in enumerate(word.split("-")):
            if piece:
                out.append(("-" if i else "") + piece[0].upper())
    return out


def ordinal(number: int) -> str:
    if number % 100 in (11, 12, 13):
        return f"{number}th"
    return f"{number}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th') }"


def address(details: Details) -> str:
    return f"https://doi.org/{details.doi}" if details.doi else details.url
