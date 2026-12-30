"""References in the text and in the list, in the style that the university asks for. Both come back
as runs, the same as in any paragraph of a document."""

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel

from modules.documents.schemas import Run
from modules.references import vancouver
from modules.references.apa import Apa
from modules.references.schemas import Details

Style = Literal["apa", "vancouver"]


class Cited(BaseModel):
    key: str
    locator: str = ""
    """The place in the source, as it should be printed, such as "p. 23"."""


class Listed(BaseModel):
    key: str
    number: int | None = None
    """For Vancouver. It belongs in the paragraph's marker, not in its text."""
    runs: list[Run]


class Book:
    """The sources that a whole document cites, and how each looks. Working that out takes time, so
    make one for the document and ask it about every citation."""

    def __init__(self, style: Style, library: Mapping[str, Details], order: Sequence[str]) -> None:
        """`order` has the key of each source that the text cites, in the order of the text.
        Sources that are not in it are not listed."""
        self.library = {key: library[key] for key in order}
        self._numbers = {key: n for n, key in enumerate(self.library, 1)}
        self._apa = Apa(self.library) if style == "apa" else None

    def listed(self) -> list[Listed]:
        if self._apa:
            return [Listed(key=key, runs=self._apa.entry(key).runs) for key in self._apa.order]
        return [
            Listed(key=key, number=number, runs=vancouver.entry(self.library[key]).runs)
            for key, number in self._numbers.items()
        ]

    def in_text(self, cited: Sequence[Cited], narrative: bool = False) -> list[Run]:
        """One citation, of one source or more. `narrative` is for a name inside the sentence, such
        as Mushi (2019). Vancouver has only the number then."""
        if self._apa:
            return self._apa.in_text([(c.key, c.locator) for c in cited], narrative).runs
        return vancouver.in_text([(self._numbers[c.key], c.locator) for c in cited]).runs
